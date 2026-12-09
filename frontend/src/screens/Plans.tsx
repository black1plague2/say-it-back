import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Baby, Bandage, Droplet, FileText, HeartPulse, Pill, Plus, Wind } from "lucide-react";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";
import { saveDraft } from "../lib/draft";
import { Empty, ErrorBox, Loading, SyntheticTag } from "../components/States";

const MAX = 6000;
const ICONS: Record<string, typeof Pill> = {
  "blood-thinner": Droplet, "child-antibiotic": Baby, "heart-failure": HeartPulse, "metformin-start": Pill, "new-inhaler": Wind, "wound-care": Bandage,
};

function PointCount({ id }: { id: string }) {
  const { data } = useAsync(() => api.plan(id), [id]);
  return <span className="meta">{data ? `${data.points.length} points · ${data.points.filter((p) => p.critical).length} critical` : "…"}</span>;
}

export function Plans() {
  const { data, error, loading, reload } = useAsync(api.plans, []);
  const nav = useNavigate();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function extract() {
    setBusy(true); setErr(null);
    try {
      const r = await api.extract(text);
      if (!r.points.length) { setErr("No key points were found in that text. Paste the full care plan instructions."); return; }
      saveDraft({ title: "Pasted plan", text, points: r.points, warnings: r.warnings });
      nav("/review/custom");
    } catch (e) { setErr(e instanceof Error ? e.message : "Extraction failed."); }
    finally { setBusy(false); }
  }

  return (
    <>
      <div className="head">
        <div><h1>Pick a plan</h1><p>Six made-up plans, or paste your own.</p></div>
        <SyntheticTag />
      </div>
      {loading && <Loading label="Loading plans" />}
      {error && <ErrorBox error={error} onRetry={reload} title="Plans did not load" />}
      {data && data.length === 0 && <Empty title="No plans available">Paste a plan below instead.</Empty>}
      {data && data.length > 0 && (
        <ul className="plan-grid stagger">
          {data.map((p) => {
            const Icon = ICONS[p.id] ?? FileText;
            return (
              <li key={p.id}>
                <Link to={`/review/${p.id}`}>
                  <span className="plan-ico"><Icon size={26} aria-hidden="true" /></span>
                  <span><span className="t">{p.title}</span><PointCount id={p.id} /></span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      <details className="paste">
        <summary><Plus size={22} aria-hidden="true" />Paste your own</summary>
        <div className="paste-body">
          <div className="field">
            <label htmlFor="plan-text">Care plan text. Synthetic only.</label>
            <textarea id="plan-text" rows={8} value={text} maxLength={MAX} onChange={(e) => setText(e.target.value)} />
            <span className={`count${text.length >= MAX ? " over" : ""}`} aria-live="polite">{text.length} / {MAX}</span>
          </div>
          {err && <ErrorBox error={err} title="Could not read that plan" />}
          <div className="row">
            <button className="btn" disabled={busy || !text.trim()} onClick={extract}>{busy ? "Finding points…" : "Find key points"}</button>
          </div>
        </div>
      </details>
    </>
  );
}
