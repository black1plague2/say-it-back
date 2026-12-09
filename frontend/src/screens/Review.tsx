import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Trash2, Play } from "lucide-react";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";
import { loadDraft } from "../lib/draft";
import { startSession } from "../lib/transport";
import { KIND_LABEL } from "../lib/levels";
import { Empty, ErrorBox, Loading, SyntheticTag } from "../components/States";
import type { KeyPoint } from "../types";

export function Review() {
  const { planId = "" } = useParams();
  const custom = planId === "custom";
  const nav = useNavigate();
  const plan = useAsync(async () => {
    if (custom) {
      const d = loadDraft();
      if (!d) throw new Error("The pasted plan is no longer in this tab. Paste it again.");
      return { id: "custom", title: d.title, text: d.text, points: d.points, warnings: d.warnings, patient: "" };
    }
    return api.plan(planId);
  }, [planId]);

  const [points, setPoints] = useState<KeyPoint[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (plan.data) { setPoints(plan.data.points); setDirty(false); } }, [plan.data]);

  const edit = (id: string, patch: Partial<KeyPoint>) => { setPoints((ps) => ps.map((p) => (p.id === id ? { ...p, ...patch } : p))); setDirty(true); };
  const remove = (id: string) => { setPoints((ps) => ps.filter((p) => p.id !== id)); setDirty(true); };

  async function start() {
    if (!plan.data) return;
    setBusy(true); setErr(null);
    try {
      const body = custom || dirty ? { points, plan_text: plan.data.text } : { plan_id: planId };
      const sid = await startSession(body, plan.data.title);
      nav(`/session/${sid}`);
    } catch (e) { setErr(e instanceof Error ? e.message : "Could not start the session."); setBusy(false); }
  }

  if (plan.loading) return <Loading label="Finding the key points" />;
  if (plan.error) return <ErrorBox error={plan.error} onRetry={custom ? undefined : plan.reload} title="Could not load the plan" />;
  const d = plan.data!;
  return (
    <>
      <div className="head">
        <div>
          <h1>Check the points</h1>
          <p>{d.title}. Edit, mark critical, or remove.</p>
        </div>
        <SyntheticTag />
      </div>
      {d.warnings.length > 0 && <ErrorBox title="Extraction notes" error={d.warnings.join(" ")} />}
      {points.length === 0 ? (
        <Empty title="No points left"><p>A session needs at least one.</p><Link to="/plans">Back to the plans</Link></Empty>
      ) : (
        <ol className="pts stagger">
          {points.map((p) => (
            <li key={p.id} className="pt">
              <div className="pt-top">
                <div className="chips"><span className="tag">{KIND_LABEL[p.kind] ?? p.kind}</span>{p.critical && <span className="tag crit">Critical</span>}</div>
                <button className="btn quiet small icon" onClick={() => remove(p.id)} aria-label={`Remove point: ${p.title}`}><Trash2 size={18} aria-hidden="true" /></button>
              </div>
              <h2>{p.title}</h2>
              <details>
                <summary>Edit and source</summary>
                <div className="pt-edit">
                  <div className="field"><label htmlFor={`t-${p.id}`}>Title</label>
                    <input id={`t-${p.id}`} type="text" value={p.title} onChange={(e) => edit(p.id, { title: e.target.value })} /></div>
                  <div className="field"><label htmlFor={`k-${p.id}`}>Patient should know</label>
                    <textarea id={`k-${p.id}`} rows={2} value={p.patient_should_know} onChange={(e) => edit(p.id, { patient_should_know: e.target.value })} /></div>
                  <label className="chk"><input type="checkbox" checked={p.critical} onChange={(e) => edit(p.id, { critical: e.target.checked })} />Critical: a mistake could cause serious harm</label>
                  <p className="source">{p.source_excerpt ?? p.source_line}</p>
                </div>
              </details>
            </li>
          ))}
        </ol>
      )}
      {err && <div style={{ marginTop: 16, maxWidth: 820 }}><ErrorBox error={err} title="Could not start" /></div>}
      <div className="sticky-bar">
        <Link className="btn quiet" to="/plans">Back</Link>
        <button className="btn big" onClick={start} disabled={busy || points.length === 0}><Play size={20} aria-hidden="true" />{busy ? "Starting…" : "Start session"}</button>
      </div>
    </>
  );
}
