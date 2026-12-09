import { useCallback, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { FileText, Keyboard, Mic, Send } from "lucide-react";
import { useSessionTransport } from "../lib/transport";
import { Stage } from "../components/Stage";
import type { OrbState } from "../components/Orb";
import { VoiceControls } from "../components/VoiceControls";
import { ErrorBox } from "../components/States";
import { voiceSupported } from "../lib/voice";

function TypedComposer({ disabled, onSend, left }: { disabled: boolean; onSend: (t: string) => void; left?: React.ReactNode }) {
  const [text, setText] = useState("");
  const submit = () => { if (text.trim() && !disabled) { onSend(text); setText(""); } };
  return (
    <div className="typebar">
      {left}
      <textarea id="answer" aria-label="Patient's answer" placeholder="Type the answer. Enter sends." value={text} disabled={disabled} rows={1} maxLength={2000}
        onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
      <button className="btn icon" disabled={disabled || !text.trim()} onClick={submit} aria-label="Send"><Send size={20} aria-hidden="true" /></button>
    </div>
  );
}

export function Session() {
  const { sid = "" } = useParams();
  const t = useSessionTransport(sid);
  // Type is the default. Voice is remembered once chosen, and drops back to Type with a message if the mic is refused.
  const canVoice = voiceSupported();
  const [mode, setMode] = useState<"voice" | "type">(() => (canVoice && localStorage.getItem("sib:mode") === "voice" ? "voice" : "type"));
  const [voiceNote, setVoiceNote] = useState<string | null>(canVoice ? null : "This browser cannot record audio. Type instead.");
  const [voiceState, setVoiceState] = useState<OrbState>("idle");
  const orb = useRef<HTMLDivElement>(null);
  const choose = (m: "voice" | "type") => { setMode(m); localStorage.setItem("sib:mode", m); setVoiceNote(null); };
  const unavailable = useCallback((why: string) => { setMode("type"); setVoiceNote(why); }, []);
  const onLevel = useCallback((v: number) => { orb.current?.style.setProperty("--lvl", v.toFixed(2)); }, []);
  const missing = t.lines.length === 0 && t.error;
  if (missing) {
    return <main className="screen" style={{ padding: 24 }}><ErrorBox title="Session not found" error={t.error!}><Link to="/plans">Pick a plan</Link></ErrorBox></main>;
  }
  const orbState: OrbState = mode === "voice" ? voiceState : t.busy ? "thinking" : "idle";
  const toType = <button type="button" className="btn quiet small" onClick={() => choose("type")}><Keyboard size={18} aria-hidden="true" />Type</button>;
  const toVoice = <button type="button" className="btn quiet small icon" onClick={() => choose("voice")} aria-label="Use voice"><Mic size={20} aria-hidden="true" /></button>;
  return (
    <>
      <h1 className="sr">{t.planTitle ?? "Session"}</h1>
      <Stage view={t} orbState={orbState} ref={orb}>
        {t.error && <ErrorBox error={t.error} onRetry={t.retry} title="That answer did not go through" />}
        {voiceNote && !t.done && <p className="status err" role="alert">{voiceNote}</p>}
        {t.done ? (
          <div className="done-bar">
            <p>{t.emergency ? "Session ended." : "All points covered."}</p>
            <Link className="btn big" to={`/report/${sid}`}><FileText size={20} aria-hidden="true" />See the report</Link>
          </div>
        ) : mode === "voice" && canVoice ? (
          <VoiceControls t={t} sid={sid} onUnavailable={unavailable} onLevel={onLevel} onState={setVoiceState} left={toType} />
        ) : (
          <TypedComposer disabled={t.busy} onSend={(x) => void t.send(x)} left={canVoice ? toVoice : undefined} />
        )}
      </Stage>
    </>
  );
}
