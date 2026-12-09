import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Mic, Send, Square, Volume2, VolumeX, RotateCcw } from "lucide-react";
import type { OrbState } from "./Orb";
import type { SessionTransport } from "../lib/transport";
import { useRecorder, useSpeaker } from "../lib/voice";
import { ApiError } from "../lib/api";

type Phase = "idle" | "listening" | "sending" | "heard";

const isField = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || ["TEXTAREA", "INPUT", "SELECT"].includes(t.tagName));

/**
 * Push-to-talk. Hold the button (or Space) and speak. The audio is transcribed on the server and
 * the transcript goes through the same turn() as typed text. The agent's replies are spoken from
 * the server's own message text; every line also stays on screen.
 */
export function VoiceControls({ t, sid, onUnavailable, onLevel, onState, left }: {
  t: SessionTransport; sid: string; onUnavailable: (why: string) => void;
  /** Mic level 0..1, about 60 times a second; the stage orb listens to it. */
  onLevel?: (level: number) => void;
  onState?: (s: OrbState) => void;
  /** Sits to the left of the talk button (the Type toggle). */
  left?: ReactNode;
}) {
  const mic = useRecorder(onLevel);
  const speaker = useSpeaker(sid);
  const [phase, setPhase] = useState<Phase>("idle");
  const [heard, setHeard] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [muted, setMuted] = useState(() => localStorage.getItem("sib:muted") === "1");
  const [confirm, setConfirm] = useState(() => localStorage.getItem("sib:confirm") !== "0");
  const ready = mic.state === "ready" || mic.state === "recording";

  // Ask for the microphone when voice mode opens; hand back to typed mode if that fails.
  const { open, close } = mic;
  useEffect(() => {
    let live = true;
    void open().then((why) => { if (live && why) onUnavailable(why); });
    return () => { live = false; close(); };
  }, [open, close, onUnavailable]);

  // Speak the agent's new lines after each turn (and the open question when voice mode starts).
  const spokenTo = useRef(-1);
  const { speak, stop: stopSpeech } = speaker;
  useEffect(() => {
    if (!ready) return;
    const last = t.lines[t.lines.length - 1];
    if (!last || last.id === spokenTo.current) return;
    spokenTo.current = last.id;
    if (last.role !== "agent" || muted) return;
    let i = t.lines.length;
    while (i > 0 && t.lines[i - 1].role === "agent") i--;
    speak(t.lines.slice(i));
  }, [t.lines, ready, muted, speak]);

  const toggleMute = () => { const m = !muted; setMuted(m); localStorage.setItem("sib:muted", m ? "1" : "0"); if (m) stopSpeech(); };
  const toggleConfirm = () => { const c = !confirm; setConfirm(c); localStorage.setItem("sib:confirm", c ? "1" : "0"); };

  const begin = useCallback(() => {
    if (phase === "sending" || t.busy || t.done || mic.state !== "ready") return;
    stopSpeech();  // the patient talking always wins over the voice
    setErr(null); setHeard("");
    mic.start();
    setPhase("listening");
  }, [phase, t.busy, t.done, mic, stopSpeech]);

  const finish = useCallback(async () => {
    if (phase !== "listening") return;
    const blob = await mic.stop();
    if (!blob) { setPhase("idle"); setErr("That was too short. Hold the button while you speak."); return; }
    setPhase("sending");
    try {
      if (confirm) { setHeard(await t.transcribe(blob)); setPhase("heard"); }
      else { await t.sendAudio(blob); setPhase("idle"); }
    } catch (e) {
      setPhase("idle");
      setErr(e instanceof ApiError || e instanceof Error ? e.message : "Something went wrong. Try again, or type your answer.");
    }
  }, [phase, mic, confirm, t]);

  // Space = push to talk (not while typing in a field).
  useEffect(() => {
    const down = (e: KeyboardEvent) => { if (e.code === "Space" && !isField(e.target) && !phaseLock(phase)) { e.preventDefault(); if (!e.repeat) begin(); } };
    const up = (e: KeyboardEvent) => { if (e.code === "Space" && !isField(e.target)) { e.preventDefault(); void finish(); } };
    window.addEventListener("keydown", down); window.addEventListener("keyup", up);
    return () => { window.removeEventListener("keydown", down); window.removeEventListener("keyup", up); };
  }, [begin, finish, phase]);

  const sendHeard = async () => {
    const text = heard.trim();
    if (!text) return;
    setPhase("idle"); setHeard("");
    await t.send(text);
  };

  const listening = phase === "listening";
  const orb: OrbState = listening ? "listening" : speaker.speaking ? "speaking" : phase === "sending" || t.busy ? "thinking" : "idle";
  useEffect(() => { onState?.(orb); }, [orb, onState]);
  const status =
    listening ? "Listening. Let go when you are done."
    : phase === "sending" ? (confirm ? "Working out what you said…" : "Sending…")
    : speaker.speaking ? "Speaking…"
    : t.done ? "Session ended."
    : mic.state === "asking" ? "Allow the microphone to start."
    : "Hold to talk, or hold Space.";

  return (
    <div className="voice" data-voice style={{ display: "contents" }}>
      {phase === "heard" && (
        <div className="heard">
          <label htmlFor="heard" className="label">Heard. Fix it if wrong.</label>
          <textarea id="heard" value={heard} rows={2} maxLength={2000} onChange={(e) => setHeard(e.target.value)} autoFocus
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void sendHeard(); } }} />
          <div className="row">
            <button type="button" className="btn" disabled={!heard.trim() || t.busy} onClick={() => void sendHeard()}><Send size={18} aria-hidden="true" />Send</button>
            <button type="button" className="btn quiet" onClick={() => { setPhase("idle"); setHeard(""); }}><RotateCcw size={18} aria-hidden="true" />Talk again</button>
          </div>
        </div>
      )}
      <p className="status" role="status">{status}</p>
      {err && <p className="status err" role="alert">{err}</p>}
      {speaker.failed && <p className="status">The voice could not play. The text is the same.</p>}

      <div className="ctrls">
        {left}
        <button type="button" className={`ptt${listening ? " on" : ""}`} aria-pressed={listening} disabled={!ready || phase === "sending" || t.busy || t.done}
          aria-label="Push to talk. Hold to record your answer."
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); begin(); }}
          onPointerUp={() => void finish()} onPointerCancel={() => void finish()}
          onKeyDown={(e) => { if (e.code === "Space") e.preventDefault(); }} onContextMenu={(e) => e.preventDefault()}>
          <Mic size={30} aria-hidden="true" />
        </button>
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className="btn quiet small icon" aria-pressed={muted} aria-label={muted ? "Turn the voice on" : "Turn the voice off"} onClick={toggleMute}>
            {muted ? <VolumeX size={20} aria-hidden="true" /> : <Volume2 size={20} aria-hidden="true" />}
          </button>
          {speaker.speaking && <button type="button" className="btn quiet small icon" aria-label="Stop speaking" onClick={stopSpeech}><Square size={18} aria-hidden="true" /></button>}
        </div>
      </div>
      <label className="chk"><input type="checkbox" checked={confirm} onChange={toggleConfirm} />Check before sending</label>
    </div>
  );
}

const phaseLock = (p: Phase) => p === "heard" || p === "sending";
