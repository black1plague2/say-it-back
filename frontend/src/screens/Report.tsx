import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowRight, Printer, Repeat } from "lucide-react";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";
import { useSample } from "../lib/sample";
import { LEVEL_ORDER, KIND_LABEL } from "../lib/levels";
import { Glyph, LEVEL_SHORT, LevelBadge } from "../components/Level";
import { EmergencyBanner, ErrorBox, Loading, SyntheticTag } from "../components/States";
import type { Report, ReportPoint } from "../types";

// One short action per level; the long backend note stays in "How it went".
const NEXT: Record<string, string> = {
  unprompted: "Nothing to do.",
  after_cue: "Quick re-check.",
  after_reteach: "Re-check at the next contact.",
  not_yet: "Go over it in person.",
};
function nextStep(p: ReportPoint): string {
  if (!p.level) return "Not covered. Go over it with the patient.";
  return NEXT[p.level] ?? "Re-check at the next contact.";
}
const trimEnd = (t: string) => t.trim().replace(/[.!?]+$/, "");

function Sheet({ r, date }: { r: Report; date: string }) {
  const total = LEVEL_ORDER.reduce((n, l) => n + (r.summary[l] ?? 0), 0) || 1;
  return (
    <article className="report stagger">
      <header>
        <div className="row" style={{ justifyContent: "space-between" }}><span className="meta">Care-team report · {date}</span><SyntheticTag /></div>
        <h1>{r.plan_title ?? "Pasted plan"}</h1>
      </header>
      {r.emergency && <EmergencyBanner text="The session stopped: the patient described a symptom that may be an emergency." />}
      <div>
        <div className="stack" aria-hidden="true">
          {LEVEL_ORDER.filter((l) => (r.summary[l] ?? 0) > 0).map((l) => <i key={l} className={`lv-${l}`} style={{ flex: r.summary[l] / total }} />)}
        </div>
        <ul className="sum" style={{ marginTop: 12 }} aria-label="Summary by level">
          {LEVEL_ORDER.map((l) => (
            <li key={l} className={`lv-${l}`}><Glyph level={l} size={20} /><b>{r.summary[l] ?? 0}</b>{LEVEL_SHORT[l]}</li>
          ))}
          {(r.summary.not_covered ?? 0) > 0 && <li className="lv-pending"><Glyph level="pending" size={20} /><b>{r.summary.not_covered}</b>Not covered</li>}
        </ul>
      </div>
      {r.points.map((p, i) => {
                const quote = p.patient_words[p.patient_words.length - 1];
        const unsafe = p.attempts.find((a) => a.verdict === "dangerous");
        return (
          <section key={p.id} className="rp" aria-labelledby={`rp-${p.id}`}>
            <div className="row" style={{ gap: 8 }}>
              <LevelBadge level={p.level} />
              <span className="tag">{KIND_LABEL[p.kind] ?? p.kind}</span>{p.critical && <span className="tag crit">Critical</span>}
            </div>
            <h2 id={`rp-${p.id}`}>{i + 1}. {p.title}</h2>
            {quote && <p className="rp-q"><mark>{quote}</mark></p>}
            {unsafe && <p className="flag flag-unsafe"><AlertTriangle size={16} aria-hidden="true" /><span>Once said: "{trimEnd(unsafe.text)}"</span></p>}
            {p.parroted && <p className="flag"><Repeat size={16} aria-hidden="true" /><span>First answer echoed the helper</span></p>}
            <p className="next"><ArrowRight size={18} aria-hidden="true" /><span><b>Next:</b> {nextStep(p)}</span></p>
            <details>
              <summary>How it went{p.attempts.length > 0 ? ` (${p.attempts.length})` : ""}</summary>
              {p.attempts.length > 0 && (
                <ul>
                  {p.attempts.map((a, k) => (
                    <li key={k}>{a.task === "apply" ? "What would you do" : "Say it back"}: "{a.text}" Graded {a.verdict}{a.parrot ? ", repeats the wording it was given" : ""}.</li>
                  ))}
                </ul>
              )}
              {p.follow_up && <p className="meta">{p.follow_up}</p>}
              <p className="source">{p.source_excerpt ?? p.source_line}</p>
            </details>
          </section>
        );
      })}
      {r.open_questions.length > 0
        ? <details className="rp"><summary>Open questions ({r.open_questions.length})</summary><ul>{r.open_questions.map((q, i) => <li key={i}>{q}</li>)}</ul></details>
        : <p className="meta">No open questions.</p>}
      <p className="disc-note">{r.disclaimer}</p>
    </article>
  );
}

function Live({ sid }: { sid: string }) {
  const { data, error, reload } = useAsync(() => api.report(sid), [sid]);
  if (error) return <ErrorBox error={error} onRetry={reload} title="The report did not load" />;
  if (!data) return <Loading label="Building the report" />;
  return <Sheet r={data} date={new Date().toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })} />;
}

function Sample() {
  const { data, error, reload } = useSample();
  if (error) return <ErrorBox error={error} onRetry={reload} title="The sample report did not load" />;
  if (!data) return <Loading label="Loading the sample report" />;
  return <Sheet r={{ ...data.report, plan_title: `${data.plan_title} (sample)` }} date={`Recorded ${data.recorded}`} />;
}

export function ReportScreen() {
  const { sid = "" } = useParams();
  // Disclosures open while printing so the paper copy has everything.
  useEffect(() => {
    let shut: HTMLDetailsElement[] = [];
    const before = () => { shut = [...document.querySelectorAll<HTMLDetailsElement>(".report details:not([open])")]; shut.forEach((d) => { d.open = true; }); };
    const after = () => { shut.forEach((d) => { d.open = false; }); shut = []; };
    window.addEventListener("beforeprint", before); window.addEventListener("afterprint", after);
    return () => { window.removeEventListener("beforeprint", before); window.removeEventListener("afterprint", after); };
  }, []);
  return (
    <>
      <div className="actions">
        <button className="btn" onClick={() => window.print()}><Printer size={18} aria-hidden="true" />Print</button>
        <Link className="btn quiet" to={sid === "sample" ? "/replay" : "/plans"}>{sid === "sample" ? "Watch again" : "Try another plan"}</Link>
      </div>
      {sid === "sample" ? <Sample /> : <Live sid={sid} />}
    </>
  );
}
