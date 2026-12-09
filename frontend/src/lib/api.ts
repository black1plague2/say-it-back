import type { EvalData, ExtractionResult, KeyPoint, PlanDetail, PlanSummary, Report, SampleSession, TurnResult, VoiceTurnResult } from "../types";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: init?.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : undefined,
    });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }
  if (!res.ok) {
    let msg = `The server returned an error (${res.status}).`;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") msg = j.detail;
      else if (res.status === 422) msg = "That input was not accepted. Check it and try again.";
    } catch { /* keep default */ }
    throw new ApiError(res.status, msg);
  }
  try { return (await res.json()) as T; }
  catch { throw new ApiError(res.status, "The server sent something unexpected."); }
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  plans: () => call<PlanSummary[]>("/api/plans"),
  plan: (id: string) => call<PlanDetail>(`/api/plans/${encodeURIComponent(id)}`),
  extract: (text: string) => call<ExtractionResult>("/api/extract", post({ text })),
  createSession: (body: { plan_id?: string; points?: KeyPoint[]; plan_text?: string }) =>
    call<TurnResult & { session_id: string }>("/api/sessions", post(body)),
  turn: (sid: string, text: string) => call<TurnResult>(`/api/sessions/${sid}/turn`, post({ text })),
  /** Audio in, transcript out. send=true also runs the turn; send=false only transcribes. */
  voiceTurn: (sid: string, audio: Blob, send: boolean) => {
    const f = new FormData();
    f.append("audio", audio, audio.type.includes("mp4") ? "a.mp4" : "a.webm");
    f.append("send", String(send));
    return call<VoiceTurnResult>(`/api/sessions/${sid}/voice-turn`, { method: "POST", body: f });
  },
  /** WAV for one message the session produced. */
  tts: async (sid: string, messageId: string): Promise<Blob> => {
    let res: Response;
    try { res = await fetch(`/api/sessions/${sid}/tts`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message_id: messageId }) }); }
    catch { throw new ApiError(0, "Could not reach the server."); }
    if (!res.ok) throw new ApiError(res.status, "The voice is unavailable right now.");
    return res.blob();
  },
  report: (sid: string) => call<Report>(`/api/sessions/${sid}/report`),
  sample: () => call<SampleSession>("/api/sample-session"),
  /** Resolves to null when the evaluation has not been run (404 or non-JSON). */
  async evaluation(): Promise<EvalData | null> {
    try { return await call<EvalData>("/api/eval"); }
    catch (e) {
      if (e instanceof ApiError && (e.status === 404 || e.status === 405 || e.status === 200)) return null;
      throw e;
    }
  },
};
