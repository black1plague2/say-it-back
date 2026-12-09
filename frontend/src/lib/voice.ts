/** Browser side of voice mode: a push-to-talk recorder with a level meter, and a speaker that plays the server's audio. */
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Line } from "../types";

export const MAX_RECORD_MS = 30_000;
const MIN_RECORD_MS = 500;

export const voiceSupported = () =>
  typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

function pickMime(): string | undefined {
  return ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m));
}

export type MicState = "off" | "asking" | "ready" | "recording";

export interface Recorder {
  state: MicState;
  /** Ask for the microphone. Resolves to an error message, or null when it is ready. */
  open: () => Promise<string | null>;
  close: () => void;
  start: () => void;
  /** Stops and resolves with the recording, or null when it was too short. */
  stop: () => Promise<Blob | null>;
  /** Set to the current mic level (0..1) by the animation loop; read it from a ref so the page does not re-render 60 times a second. */
  meter: React.RefObject<HTMLDivElement | null>;
}

export function useRecorder(onLevel?: (level: number) => void): Recorder {
  const levelCb = useRef(onLevel);
  levelCb.current = onLevel;
  const [state, setState] = useState<MicState>("off");
  const stream = useRef<MediaStream | null>(null);
  const ctx = useRef<AudioContext | null>(null);
  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const t0 = useRef(0);
  const raf = useRef(0);
  const cap = useRef<number>(0);
  const meter = useRef<HTMLDivElement | null>(null);
  const done = useRef<((b: Blob | null) => void) | null>(null);
  const gen = useRef(0);  // bumps on close so a getUserMedia that resolves late does not leave the mic open

  const close = useCallback(() => {
    gen.current++;
    cancelAnimationFrame(raf.current);
    clearTimeout(cap.current);
    if (rec.current && rec.current.state !== "inactive") { rec.current.onstop = null; rec.current.stop(); }
    rec.current = null;
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    void ctx.current?.close().catch(() => {});
    ctx.current = null;
    if (meter.current) meter.current.style.transform = "scaleX(0)";
    levelCb.current?.(0);
    setState("off");
  }, []);

  useEffect(() => close, [close]);

  const open = useCallback(async () => {
    if (!voiceSupported()) return "This browser cannot record audio. Type your answers instead.";
    if (stream.current) return null;
    setState("asking");
    const mine = gen.current;
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (gen.current !== mine || stream.current) { s.getTracks().forEach((t) => t.stop()); return null; }
      stream.current = s;
      const AC = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const c = new AC();
      ctx.current = c;
      const an = c.createAnalyser();
      an.fftSize = 512;
      c.createMediaStreamSource(s).connect(an);
      const buf = new Uint8Array(an.fftSize);
      const loop = () => {
        an.getByteTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
        const level = Math.min(1, (peak / 128) * 2.2);
        if (meter.current) meter.current.style.transform = `scaleX(${level.toFixed(2)})`;
        levelCb.current?.(level);
        raf.current = requestAnimationFrame(loop);
      };
      loop();
      setState("ready");
      return null;
    } catch (e) {
      setState("off");
      const name = e instanceof DOMException ? e.name : "";
      return name === "NotAllowedError" || name === "SecurityError"
        ? "The microphone is blocked. Allow it in the browser, or type your answers."
        : name === "NotFoundError" ? "No microphone was found. Type your answers instead."
        : "The microphone could not be opened. Type your answers instead.";
    }
  }, []);

  const start = useCallback(() => {
    if (!stream.current || rec.current) return;
    chunks.current = [];
    const r = new MediaRecorder(stream.current, { mimeType: pickMime() });
    r.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
    r.onstop = () => {
      const long = Date.now() - t0.current >= MIN_RECORD_MS;
      const blob = long ? new Blob(chunks.current, { type: r.mimeType || "audio/webm" }) : null;
      rec.current = null;
      setState(stream.current ? "ready" : "off");
      done.current?.(blob); done.current = null;
    };
    t0.current = Date.now();
    r.start();
    rec.current = r;
    setState("recording");
    cap.current = window.setTimeout(() => { if (rec.current === r) r.stop(); }, MAX_RECORD_MS);
  }, []);

  const stop = useCallback(() => new Promise<Blob | null>((resolve) => {
    clearTimeout(cap.current);
    const r = rec.current;
    if (!r || r.state === "inactive") { resolve(null); return; }
    done.current = resolve;
    r.stop();
  }), []);

  return { state, open, close, start, stop, meter };
}

export interface Speaker {
  speaking: boolean;
  /** Text of the line being spoken, for the "Speaking" label. */
  stop: () => void;
  /** Speak these lines in order. Fetches all of them at once, plays them one after another. */
  speak: (lines: Line[]) => void;
  failed: boolean;
}

export function useSpeaker(sid: string): Speaker {
  const [speaking, setSpeaking] = useState(false);
  const [failed, setFailed] = useState(false);
  const gen = useRef(0);           // bumps on every stop/new speak so stale playback ends quietly
  const audio = useRef<HTMLAudioElement | null>(null);

  const stop = useCallback(() => {
    gen.current++;
    if (audio.current) { audio.current.pause(); audio.current.src = ""; audio.current = null; }
    setSpeaking(false);
  }, []);

  const speak = useCallback((lines: Line[]) => {
    stop();
    const mine = gen.current;
    const ids = lines.filter((l) => l.role === "agent" && l.mid).map((l) => l.mid!);
    if (!ids.length) return;
    setFailed(false);
    setSpeaking(true);
    const blobs = ids.map((id) => api.tts(sid, id).catch(() => null));  // parallel fetch hides most of the latency
    void (async () => {
      for (const p of blobs) {
        const b = await p;
        if (gen.current !== mine) return;
        if (!b) { setFailed(true); continue; }
        const url = URL.createObjectURL(b);
        const a = new Audio(url);
        audio.current = a;
        await new Promise<void>((res) => { a.onended = () => res(); a.onerror = () => { setFailed(true); res(); }; a.play().catch(() => { setFailed(true); res(); }); });
        URL.revokeObjectURL(url);
        if (gen.current !== mine) return;
      }
      if (gen.current === mine) { audio.current = null; setSpeaking(false); }
    })();
  }, [sid, stop]);

  useEffect(() => stop, [stop]);
  return { speaking, stop, speak, failed };
}
