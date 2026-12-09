import { forwardRef, useEffect, useRef, useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, CircleHelp, Quote, ScrollText, X } from "lucide-react";
import type { Line } from "../types";
import type { SessionView } from "../lib/transport";
import { Ladder } from "./Ladder";
import { Orb, type OrbState } from "./Orb";
import { EmergencyBanner, SyntheticTag } from "./States";

const KIND_LABEL: Record<string, string> = {
  explain: "From the plan", say_back: "Say it back", apply: "What would you do", cue: "A hint", reteach: "Said again",
  off_plan: "Not in the plan", closing: "Finished",
};

function NoteIcon({ tone }: { tone: "ok" | "warn" | "bad" }) {
  return tone === "ok" ? <CheckCircle2 size={16} aria-hidden="true" /> : tone === "bad" ? <AlertTriangle size={16} aria-hidden="true" /> : <CircleHelp size={16} aria-hidden="true" />;
}

/** The current exchange: the helper's latest lines, and the patient's last words. */
function current(lines: Line[]) {
  const l = lines.filter((x) => x.kind !== "emergency");
  let end = l.length;
  while (end > 0 && l[end - 1].role === "patient") end--;
  let start = end;
  while (start > 0 && l[start - 1].role === "agent") start--;
  const run = l.slice(start, end);
  const patient = [...l].reverse().find((x) => x.role === "patient");
  return { run, patient };
}

const Drawer = forwardRef<HTMLButtonElement, { open: boolean; onClose: () => void; lines: Line[] }>(function Drawer({ open, onClose, lines }, closeRef) {
  return (
    <>
      {open && <div className="scrim" onClick={onClose} aria-hidden="true" />}
      <aside id="drawer" className={`drawer${open ? " open" : ""}`} aria-label="Full transcript" inert={!open}>
        <header>
          <h2>Transcript</h2>
          <button type="button" className="btn quiet icon" ref={closeRef} onClick={onClose} aria-label="Close transcript"><X size={20} aria-hidden="true" /></button>
        </header>
        <div className="log">
          {lines.filter((l) => l.kind !== "emergency").map((l) => (
            <div key={l.id} className={l.role === "patient" ? "pat" : ""}>
              <span className="who">{l.role === "patient" ? "Patient" : "Say It Back"}</span>
              <p>{l.text}</p>
              {l.note && <p className={`note ${l.note.tone}`} style={{ borderLeft: 0, paddingLeft: 0, marginTop: 4 }}><NoteIcon tone={l.note.tone} /> {l.note.text}</p>}
              {(l.source_excerpt || l.source_line) && (
                <details>
                  <summary>From the plan</summary>
                  <p className="source">{l.source_excerpt ?? l.source_line}</p>
                </details>
              )}
            </div>
          ))}
        </div>
      </aside>
    </>
  );
});

/**
 * The voice stage: ladder pills on top, the orb and the current helper line in the middle,
 * the patient's last words and the controls (`children`) at the bottom, the transcript in a drawer.
 */
export const Stage = forwardRef<HTMLDivElement, { view: SessionView; orbState: OrbState; children: ReactNode }>(function Stage({ view, orbState, children }, orbRef) {
  const [drawer, setDrawer] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!drawer) return;
    close.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setDrawer(false); toggle.current?.focus(); } };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [drawer]);

  const emergency = view.lines.find((l) => l.kind === "emergency");
  const { run, patient } = current(view.lines);
  const main = run[run.length - 1];
  const pre = run.slice(0, -1);
  const src = [...run].reverse().find((l) => l.source_excerpt || l.source_line);
  const label = view.busy ? "Thinking…" : KIND_LABEL[main?.kind ?? ""] ?? "";
  return (
    <div className="stage">
      {emergency && <EmergencyBanner text={emergency.text} />}
      <div className="stage-top">
        <Ladder statuses={view.statuses} />
        <div className="right">
          <SyntheticTag />
          <button type="button" ref={toggle} className="btn quiet small" aria-expanded={drawer} aria-controls="drawer" onClick={() => setDrawer(true)}>
            <ScrollText size={18} aria-hidden="true" /><span className="sr-sm">Transcript</span>
          </button>
        </div>
      </div>

      <div className="stage-mid">
        <Orb state={orbState} ref={orbRef} />
        <div className="say-wrap" aria-live="polite" aria-atomic="false">
          <span className="kind">{label || "\u00a0"}</span>
          {pre.map((l) => <p key={l.id} className="say-pre">{l.text}</p>)}
          {main && <p key={main.id} className={`say${main.text.length > 150 ? " long" : ""}`}>{main.text}</p>}
          {src && (
            <details className="src">
              <summary><Quote size={14} aria-hidden="true" />From your plan</summary>
              <p className="source">{src.source_excerpt ?? src.source_line}</p>
            </details>
          )}
        </div>
      </div>

      <div className="stage-bot">
        <div className="said">
          {patient && <p><mark>{patient.text}</mark></p>}
          {patient?.note && <p className={`note ${patient.note.tone}`}><NoteIcon tone={patient.note.tone} />{patient.note.text}</p>}
        </div>
        {children}
      </div>
      <Drawer open={drawer} onClose={() => { setDrawer(false); toggle.current?.focus(); }} lines={view.lines} ref={close} />
    </div>
  );
});
