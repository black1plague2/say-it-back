/**
 * The seam between the Session screen and where its turns come from.
 * The screen only reads a SessionView and calls send(). Typed mode and the replay both
 * produce a SessionView. Voice adds transcribe() / sendAudio() on the same transport: the
 * audio goes to the server, the transcript goes through the same turn() as typed text.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import type { AgentMessage, KeyPoint, Line, PointStatus, TurnResult } from "../types";

export interface SessionView {
  lines: Line[];
  statuses: PointStatus[];
  done: boolean;
  emergency: boolean;
  busy: boolean;
  error: string | null;
  planTitle: string | null;
}
export interface SessionTransport extends SessionView {
  /** Send the patient's answer (typed text, or a transcript that the patient has checked). */
  send: (text: string) => Promise<void>;
  /** Voice: transcribe only, so the patient can check and edit before it counts. Throws ApiError. */
  transcribe: (audio: Blob) => Promise<string>;
  /** Voice: transcribe and send in one step. Returns the transcript. Throws ApiError. */
  sendAudio: (audio: Blob) => Promise<string>;
  retry: () => void;
}

interface Stored { lines: Line[]; statuses: PointStatus[]; done: boolean; emergency: boolean; planTitle: string | null }
const key = (sid: string) => `sib:session:${sid}`;

const toLines = (msgs: AgentMessage[], from: number): Line[] =>
  msgs.map((m, i) => ({ id: from + i, mid: m.id, role: "agent", kind: m.kind, text: m.text, source_line: m.source_line, source_excerpt: m.source_excerpt }));

/** Creates a session on the server and stores its first turn so the Session screen can open it. */
export async function startSession(
  body: { plan_id?: string; points?: KeyPoint[]; plan_text?: string }, planTitle: string | null,
): Promise<string> {
  const r = await api.createSession(body);
  const s: Stored = { lines: toLines(r.messages, 0), statuses: r.statuses, done: r.done, emergency: r.emergency, planTitle };
  sessionStorage.setItem(key(r.session_id), JSON.stringify(s));
  return r.session_id;
}

export function useSessionTransport(sid: string): SessionTransport {
  const [state, setState] = useState<Stored | null>(() => {
    try { const r = sessionStorage.getItem(key(sid)); return r ? (JSON.parse(r) as Stored) : null; } catch { return null; }
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pending = useRef<string | null>(null);
  const next = useRef(state ? Math.max(0, ...state.lines.map((l) => l.id)) + 1 : 0);

  useEffect(() => { if (state) sessionStorage.setItem(key(sid), JSON.stringify(state)); }, [sid, state]);

  const apply = useCallback((r: TurnResult) => {
    setState((s) => {
      if (!s) return s;
      const start = next.current;
      next.current += r.messages.length;
      // The server returns the messages of this turn only.
      return { ...s, lines: [...s.lines, ...toLines(r.messages, start)], statuses: r.statuses, done: r.done, emergency: r.emergency };
    });
  }, []);

  const post = useCallback(async (text: string) => {
    setBusy(true); setError(null);
    try {
      const r: TurnResult = await api.turn(sid, text);
      pending.current = null;
      apply(r);
    } catch (e) {
      pending.current = text;
      setError(e instanceof ApiError && e.status === 404
        ? "This session has expired on the server. Start a new one."
        : e instanceof Error ? e.message : "Something went wrong.");
    } finally { setBusy(false); }
  }, [sid, apply]);

  const send = useCallback(async (text: string) => {
    const t = text.trim();
    if (!t || !state || state.done) return;
    setState((s) => (s ? { ...s, lines: [...s.lines, { id: next.current++, role: "patient", text: t }] } : s));
    await post(t);
  }, [post, state]);

  const transcribe = useCallback(async (audio: Blob) => {
    setBusy(true);
    try { return (await api.voiceTurn(sid, audio, false)).transcript; } finally { setBusy(false); }
  }, [sid]);

  const sendAudio = useCallback(async (audio: Blob) => {
    setBusy(true); setError(null);
    try {
      const r = await api.voiceTurn(sid, audio, true);
      if (r.sent) {
        // The transcript is the patient's line; the same turn() produced the agent's lines.
        setState((s) => (s ? { ...s, lines: [...s.lines, { id: next.current++, role: "patient", text: r.transcript }] } : s));
        apply(r);
      }
      return r.transcript;
    } finally { setBusy(false); }
  }, [sid, apply]);

  const retry = useCallback(() => { if (pending.current) void post(pending.current); }, [post]);

  if (!state) {
    return { lines: [], statuses: [], done: false, emergency: false, busy: false, planTitle: null, send, retry, transcribe, sendAudio,
      error: "This session is not open in this browser tab any more." };
  }
  return { ...state, busy, error, send, retry, transcribe, sendAudio };
}
