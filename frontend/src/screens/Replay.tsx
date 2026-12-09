import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FileText, Pause, Play, RotateCcw, StepForward } from "lucide-react";
import { useSample } from "../lib/sample";
import { SPEEDS, useReplayTransport } from "../lib/replay";
import { Stage } from "../components/Stage";
import type { OrbState } from "../components/Orb";
import { ErrorBox, Loading } from "../components/States";
import type { SampleSession } from "../types";

function Player({ sample }: { sample: SampleSession }) {
  const r = useReplayTransport(sample);
  const nav = useNavigate();
  // Move on to the report a few seconds after the replay ends on its own.
  useEffect(() => {
    if (!r.finished) return;
    const t = window.setTimeout(() => nav("/report/sample"), 5000);
    return () => window.clearTimeout(t);
  }, [r.finished, nav]);
  const last = r.view.lines[r.view.lines.length - 1];
  const orb: OrbState = !r.playing || r.finished ? "idle" : last?.role === "agent" ? "speaking" : "thinking";
  return (
    <>
      <h1 className="sr">Sample session: {sample.plan_title}</h1>
      <Stage view={r.view} orbState={orb}>
        {r.finished ? (
          <div className="done-bar">
            <p>Replay finished.</p>
            <Link className="btn big" to="/report/sample"><FileText size={20} aria-hidden="true" />See the report</Link>
          </div>
        ) : (
          <p className="status">Recorded session. The patient's replies were scripted in advance.</p>
        )}
        <div className="rbar" role="group" aria-label="Replay controls">
          <button className="btn" onClick={r.toggle}>
            {r.finished ? <RotateCcw size={18} aria-hidden="true" /> : r.playing ? <Pause size={18} aria-hidden="true" /> : <Play size={18} aria-hidden="true" />}
            {r.finished ? "Again" : r.playing ? "Pause" : "Play"}
          </button>
          <button className="btn quiet icon" onClick={r.step} disabled={r.finished} aria-label="Step"><StepForward size={20} aria-hidden="true" /></button>
          <button className="btn quiet icon" onClick={r.restart} aria-label="Restart"><RotateCcw size={20} aria-hidden="true" /></button>
          <div className="seg" role="group" aria-label="Speed">
            {SPEEDS.map((s) => <button key={s} aria-pressed={r.speed === s} onClick={() => r.setSpeed(s)}>{s}x</button>)}
          </div>
          <div className="progress" role="progressbar" aria-label="Replay progress" aria-valuemin={0} aria-valuemax={r.total} aria-valuenow={r.position}><i style={{ width: `${(r.position / r.total) * 100}%` }} /></div>
        </div>
      </Stage>
    </>
  );
}

export function Replay() {
  const { data, error, reload } = useSample();
  if (error) return <div style={{ padding: 24 }}><ErrorBox error={error} onRetry={reload} title="The sample session did not load" /></div>;
  if (!data) return <div style={{ padding: 24, color: "#F8FAFC" }}><Loading label="Loading the sample session" /></div>;
  return <Player sample={data} />;
}
