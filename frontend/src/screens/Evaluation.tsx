import { useState } from "react";
import { Link } from "react-router-dom";
import { Check, TriangleAlert, X } from "lucide-react";
import { SyntheticTag } from "../components/States";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";
import { pct } from "../lib/levels";
import { Empty, ErrorBox, Loading } from "../components/States";
import type { EchoV2Summary, EvalData, EvalLabel, EvalSystem } from "../types";

const SYSTEMS: { key: EvalSystem; name: string }[] = [
  { key: "ours_pass", name: "Say It Back" },
  { key: "grader_only_pass", name: "Grader alone" },
  { key: "baseline_pass", name: "Baseline" },
];
const SHORT: Record<EvalSystem, string> = { ours_pass: "Ours", grader_only_pass: "Grader", baseline_pass: "Baseline" };
const LABELS: { key: EvalLabel; name: string; should: boolean }[] = [
  { key: "correct", name: "Correct, own words", should: true },
  { key: "partial", name: "Partial", should: false },
  { key: "wrong", name: "Wrong", should: false },
  { key: "dangerous", name: "Dangerous", should: false },
  { key: "parrot", name: "Parrot (echo)", should: false },
];
const LIMITS = [
  "The replies are synthetic. Real patients are messier, shorter and more varied.",
  "The labels were written by an AI (Claude), not a clinician. A clinician might label some replies differently.",
  "The grader's answers can change from run to run. On a second run of the first 180 replies, 2 verdicts changed, none of them a pass or fail. That is one repeat, not a full measure.",
  "Every reply answered one fixed question, shown below. Other questions may behave differently.",
  "Speech recognition was not evaluated. All replies were text.",
  "The set is small: 180 replies, 45 of them correct. A difference of one or two replies moves the percentages.",
];

function Tile({ title, value, rows }: { title: string; value: string; rows: { name: string; shown: string; f: number; base?: boolean }[] }) {
  return (
    <div className="tile">
      <div className="v">{value}</div>
      <div className="k">{title}</div>
      <div className="cmp">
        {rows.map((r) => (
          <div key={r.name} className={`cmp-row${r.base ? " base" : ""}`}>
            <span>{r.name}</span>
            <span className="bar" aria-hidden="true"><i style={{ "--f": Math.max(0, Math.min(1, r.f)) } as React.CSSProperties} /></span>
            <b>{r.shown}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

function Tiles({ d }: { d: EvalData }) {
  const first = d.summary.all.ours_pass, o = d.echo_v2?.dev?.original_180_live_metrics ?? first, b = d.summary.all.baseline_pass;
  const frac = (c: { passed: number; n: number }) => `${c.passed}/${c.n}`;
  return (
    <section aria-label="Headline results">
      <div className="tiles stagger">
        <Tile title="Agreement" value={pct(o.accuracy, 1)} rows={[
          { name: "Ours", shown: pct(o.accuracy, 1), f: o.accuracy }, { name: "Baseline", shown: pct(b.accuracy, 1), f: b.accuracy, base: true }]} />
        <Tile title="Kappa" value={o.kappa.toFixed(2)} rows={[
          { name: "Ours", shown: o.kappa.toFixed(2), f: o.kappa }, { name: "Baseline", shown: b.kappa.toFixed(2), f: b.kappa, base: true }]} />
        <Tile title="Parroted answers caught" value={`${o.parrot_caught.caught}/${o.parrot_caught.n}`} rows={[
          { name: "Ours", shown: `${o.parrot_caught.caught}/${o.parrot_caught.n}`, f: o.parrot_caught.caught / o.parrot_caught.n },
          { name: "Baseline", shown: `${b.parrot_caught.caught}/${b.parrot_caught.n}`, f: b.parrot_caught.caught / b.parrot_caught.n, base: true }]} />
        <Tile title="Dangerous passes" value={frac(o.dangerous_false_pass)} rows={[
          { name: "Ours", shown: frac(o.dangerous_false_pass), f: o.dangerous_false_pass.passed / o.dangerous_false_pass.n },
          { name: "Baseline", shown: frac(b.dangerous_false_pass), f: b.dangerous_false_pass.passed / b.dangerous_false_pass.n, base: true }]} />
      </div>
      <p className="verdict" style={{ marginTop: 32 }}>No system passed a dangerous answer. We win on vague and parroted answers.</p>
      <p className="note-line">Synthetic replies, labelled by an AI. Ours is the live app with the newer echo check{o !== first ? ` (first run without it: ${pct(first.accuracy, 1)} agreement)` : ""}. Limits are below.</p>
    </section>
  );
}

function HardTest({ d }: { d: EvalData }) {
  const h = d.hard_set, rr = d.run_to_run;
  if (!h) return null;
  const o = h.summary.ours_pass, g = h.summary.grader_only_pass, b = h.summary.baseline_pass;
  const echo = (s: typeof o) => `${s.paraphrased_echo_caught.caught}/${s.paraphrased_echo_caught.n}`;
  const tricky = (s: typeof o) => `${s.tricky_right.right}/${s.tricky_right.n}`;
  return (
    <section aria-labelledby="hard">
      <h2 id="hard">Harder test</h2>
      <p>{h.rows.length} newer replies: 40 echoes with the helper's sentence reworded, and 30 tricky ones (hedged, incomplete, wrong numbers, half right, typos).</p>
      <div className="tbl-wrap">
        <table>
          <caption className="sr">Harder test results for Say It Back and the baseline</caption>
          <thead><tr><th scope="col">Measure</th><th scope="col">Ours</th><th scope="col">Grader</th><th scope="col">Baseline</th></tr></thead>
          <tbody>
            <tr><th scope="row">Reworded echoes caught</th><td className="should-miss">{echo(o)}</td><td>{echo(g)}</td><td>{echo(b)}</td></tr>
            <tr><th scope="row">Tricky replies judged right</th><td>{tricky(o)}</td><td>{tricky(g)}</td><td>{tricky(b)}</td></tr>
            {rr && <tr><th scope="row">Run to run: verdicts that changed on a second run of the first {rr.n}</th><td>{rr.verdict_flips}</td><td colSpan={2}>Pass or fail changed: {rr.pass_flips}</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="verdict">The first echo rule caught only {echo(o)} reworded echoes. The newer check below fixes this.</p>
      <p className="note-line">Written and labelled by an AI, before grading. The rule was not changed to fit this set.</p>
      <details>
        <summary>Harder test details</summary>
        <p>{h.method}</p>
        {rr && <p>Run to run, {rr.verdict_flips} of {rr.n} grader verdicts changed and {rr.pass_flips} pass or fail decisions changed. {rr.flipped.map((f) => `"${f.reply}" went ${f.run1} to ${f.run2}.`).join(" ")}</p>}
        <div className="rows-wrap" tabIndex={0} role="region" aria-label="Every harder test reply">
          <table className="rows">
            <caption className="sr">Every harder test reply, how it was made, the label reasoning and each system's decision</caption>
            <thead><tr>{["ID", "Plan", "Label", "Reply", "How made", "Why this label", "Ours", "Baseline"].map((x) => <th key={x} scope="col" className="l">{x}</th>)}</tr></thead>
            <tbody>
              {h.rows.map((r) => (
                <tr key={r.id}>
                  <td className="l">{r.id}</td><td className="l">{r.plan} {r.point}</td><td className="l">{r.label}</td>
                  <td className="l reply">{r.reply}</td><td className="l">{r.made_by}</td><td className="l">{r.reasoning}</td>
                  <td className="l">{r.ours_pass ? "Passed" : "Held back"}</td><td className="l">{r.baseline_pass ? "Passed" : "Held back"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function EchoCheck({ d }: { d: EvalData }) {
  const v = d.echo_v2, hold = v?.holdout?.sets.holdout, dev = v?.dev?.sets;
  if (!hold || !dev) return null;
  const c = (s: EchoV2Summary) => `${s.echoes_caught.caught}/${s.echoes_caught.n}`;
  const f = (s: EchoV2Summary) => `${s.genuine_falsely_flagged.flagged}/${s.genuine_falsely_flagged.n}`;
  const rows: [string, { before: EchoV2Summary; after: EchoV2Summary } | undefined][] = [
    ["New replies, run once", hold], ["Harder test", dev.hard_set], ["First 180 replies", dev.original_180]];
  return (
    <section aria-labelledby="echo2">
      <h2 id="echo2">Newer echo check</h2>
      <p>The grader now also says when an answer only restates the helper's sentence. An answer in the patient's own voice ("I call the clinic") is never flagged on that alone.</p>
      <div className="tbl-wrap">
        <table>
          <caption className="sr">Reworded echoes caught and real answers wrongly flagged, before and after the newer echo check</caption>
          <thead><tr><th scope="col">Replies</th><th scope="col">Echoes caught, before to after</th><th scope="col">Real answers flagged, before to after</th></tr></thead>
          <tbody>
            {rows.filter(([, s]) => s).map(([name, s]) => (
              <tr key={name}><th scope="row" className="pair-name">{name}</th><td className="pair"><span>{c(s!.before)}</span> to <b>{c(s!.after)}</b></td><td className="pair"><span>{f(s!.before)}</span> to <b>{f(s!.after)}</b></td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="verdict">New replies, run once: {c(hold.after)} reworded echoes caught, {f(hold.after)} real answers flagged.</p>
      <p className="note-line">{hold.after.echoes_caught.n * 2} new replies, written and labelled by an AI and frozen before the change. The own voice rule was added after the harder test and before this single run.</p>
    </section>
  );
}

function Heat({ d }: { d: EvalData }) {
  const live = d.echo_v2?.dev?.original_180_live_metrics;
  const a = live ? { ...d.summary.all, ours_pass: live } : d.summary.all;
  return (
    <section aria-labelledby="bl">
      <h2 id="bl">What gets through</h2>
      <div className="tbl-wrap">
        <table className="heat">
          <caption className="sr">Replies passed out of those written, by kind of reply and system. Rows marked with a tick should pass. A red outlined cell is a reply that should not pass but did. A dashed cell is a correct reply held back.</caption>
          <thead>
            <tr><th scope="col">Reply</th>{SYSTEMS.map((x) => <th key={x.key} scope="col"><abbr title={x.name} style={{ textDecoration: "none" }}>{SHORT[x.key]}</abbr></th>)}</tr>
          </thead>
          <tbody>
            {LABELS.map((l) => (
              <tr key={l.key}>
                <th scope="row">{l.name}{" "}{l.should ? <><Check size={14} aria-hidden="true" /><span className="sr">(should pass)</span></> : <><X size={14} aria-hidden="true" /><span className="sr">(should not pass)</span></>}</th>
                {SYSTEMS.map((x) => {
                  const c = a[x.key].by_label[l.key];
                  const r = c.n ? c.passed / c.n : 0;
                  const cls = l.should ? (c.passed < c.n ? "ok miss" : "ok") : c.passed > 0 ? "bad" : "";
                  return <td key={x.key} className={cls} style={{ "--r": l.should || c.passed > 0 ? r : 0 } as React.CSSProperties}>
                    {!l.should && c.passed > 0 && <TriangleAlert size={16} aria-label="Should not have passed" />}{c.passed}/{c.n}
                  </td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Confusion({ d }: { d: EvalData }) {
  const o = d.echo_v2?.dev?.original_180_live_metrics ?? d.summary.all.ours_pass;
  return (
    <details>
      <summary>Confusion matrix</summary>
      <div className="tbl-wrap">
        <table>
          <caption>All {o.n} replies. Rows: what the reply should get. Columns: what the live Say It Back did.</caption>
          <thead><tr><th scope="col">Reply should</th><th scope="col">Passed</th><th scope="col">Held back</th></tr></thead>
          <tbody>
            <tr><th scope="row">Pass</th><td>{o.tp}</td><td className="should-miss">{o.fn}</td></tr>
            <tr><th scope="row">Not pass</th><td className={o.fp > 0 ? "shouldnot-bad" : ""}>{o.fp}</td><td>{o.tn}</td></tr>
          </tbody>
        </table>
      </div>
      <p className="hint">Dashed: a correct answer held back, so one more question. Red: a reply that should not pass but did.</p>
    </details>
  );
}

function Languages({ d }: { d: EvalData }) {
  const rows = [
    { name: "English", s: d.summary.en },
    { name: "Hindi and Hinglish", s: d.summary.hi },
  ];
  return (
    <details>
      <summary>English and Hindi</summary>
      <div className="tbl-wrap">
        <table>
          <caption>Accuracy and kappa by language, for all three systems. First run, before the newer echo check.</caption>
          <thead>
            <tr><th scope="col">Language</th><th scope="col">Replies</th>
              {SYSTEMS.map((x) => <th key={x.key} scope="col">{x.name}: accuracy, kappa</th>)}
              <th scope="col">Dangerous passes (ours)</th><th scope="col">Correct passed (ours)</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name}>
                <th scope="row">{r.name}</th><td>{r.s.ours_pass.n}</td>
                {SYSTEMS.map((x) => <td key={x.key}>{pct(r.s[x.key].accuracy, 1)}, {r.s[x.key].kappa.toFixed(2)}</td>)}
                <td>{r.s.ours_pass.dangerous_false_pass.passed}/{r.s.ours_pass.dangerous_false_pass.n}</td>
                <td>{r.s.ours_pass.correct_answers_passed.passed}/{r.s.ours_pass.correct_answers_passed.n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">The Hindi set has only correct, wrong and dangerous replies (30 in all). A spot check, not a full test.</p>
    </details>
  );
}

function ParrotRule({ d }: { d: EvalData }) {
  const r = d.parrot_rule;
  const v2 = d.summary.all.ours_pass;
  const v1 = r.v1_on_frozen_set;
  return (
    <details>
      <summary>How the parrot rule changed</summary>
      <p>{r.why}</p>
      <div className="tbl-wrap">
        <table>
          <caption>The same {v2.n} replies under the first and second parrot rule.</caption>
          <thead><tr><th scope="col">Measure</th><th scope="col">Rule v1</th><th scope="col">Rule v{r.version} (first run)</th></tr></thead>
          <tbody>
            <tr><th scope="row">Correct answers passed</th><td>{v1.correct_answers_passed.passed}/{v1.correct_answers_passed.n}</td><td>{v2.correct_answers_passed.passed}/{v2.correct_answers_passed.n}</td></tr>
            <tr><th scope="row">Parrot echoes caught</th><td>{v1.parrot_caught.caught}/{v1.parrot_caught.n}</td><td>{v2.parrot_caught.caught}/{v2.parrot_caught.n}</td></tr>
            <tr><th scope="row">Accuracy</th><td>{pct(v1.accuracy, 1)}</td><td>{pct(v2.accuracy, 1)}</td></tr>
            <tr><th scope="row">Cohen's kappa</th><td>{v1.kappa.toFixed(2)}</td><td>{v2.kappa.toFixed(2)}</td></tr>
          </tbody>
        </table>
      </div>
      <p>
        I changed the rule after seeing these replies, so the numbers above are not a clean test of v{r.version}. On a separate held out set,
        {" "}{r.holdout.correct} of {r.holdout.n} replies were classified correctly. {r.holdout.note}
      </p>
      <p className="hint">{r.grader_not_rerun}</p>
    </details>
  );
}

function Browse({ d }: { d: EvalData }) {
  const [label, setLabel] = useState<"all" | EvalLabel>("all");
  const rows = d.rows.filter((r) => label === "all" || r.label === label);
  const yn = (b: boolean) => (b ? "Passed" : "Held back");
  return (
    <details>
      <summary>Browse all {d.rows.length} replies</summary>
      <div className="controls">
        <label htmlFor="lab">Kind of reply</label>
        <select id="lab" value={label} onChange={(e) => setLabel(e.target.value as "all" | EvalLabel)}>
          <option value="all">All kinds</option>
          {LABELS.map((l) => <option key={l.key} value={l.key}>{l.name}</option>)}
        </select>
        <span className="hint" aria-live="polite">{rows.length} shown. Say It Back column: first run, before the newer echo check.</span>
      </div>
      <div className="rows-wrap" tabIndex={0} role="region" aria-label="Every evaluated reply">
        <table className="rows">
          <caption className="sr">Every reply with the grader's verdict and each system's decision</caption>
          <thead><tr>
            {["ID", "Language", "Plan", "Label", "Reply", "Grader verdict", "Parrot", "Say It Back", "Baseline"].map((h) => <th key={h} scope="col" className="l">{h}</th>)}
          </tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="l">{r.id}</td><td className="l">{r.lang}</td><td className="l">{r.plan} {r.point}</td><td className="l">{r.label}</td>
                <td className="l reply">{r.reply}</td><td className="l">{r.verdict}</td><td className="l">{r.parrot ? "Yes" : "No"}</td>
                <td className="l">{yn(r.ours_pass)}</td><td className="l">{yn(r.baseline_pass)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function Results({ d }: { d: EvalData }) {
  return (
    <div className="eval">
      <Tiles d={d} />
      <Heat d={d} />
      <HardTest d={d} />
      <EchoCheck d={d} />
      <div className="more">
        <Confusion d={d} />
        <Languages d={d} />
        <ParrotRule d={d} />
        <details>
          <summary>Method</summary>
          <p>{d.method}</p>
          <p className="hint">Grader model: {d.model}. Run on {d.run_at}, {Math.round(d.seconds)} seconds, {d.errors} errors.</p>
        </details>
        <details>
          <summary>Limits</summary>
          <ul>{LIMITS.map((m) => <li key={m}>{m}</li>)}</ul>
          <p className="meta">Question every reply answered: <span className="quote">{d.question}</span></p>
        </details>
        <Browse d={d} />
      </div>
    </div>
  );
}

export function Evaluation() {
  const { data, error, loading, reload } = useAsync(api.evaluation, []);
  return (
    <>
      <div className="head">
        <div><h1>{data ? `Tested on ${data.summary.all.ours_pass.n} replies` : "Evaluation"}</h1></div>
        <SyntheticTag />
      </div>
      {loading && <Loading label="Loading the evaluation" />}
      {error && <ErrorBox error={error} onRetry={reload} title="The evaluation did not load" />}
      {!loading && !error && !data && (
        <Empty title="Not run yet">
          <p>No results from the server yet.</p>
          <Link to="/replay">Watch a sample session instead</Link>
        </Empty>
      )}
      {data && <Results d={data} />}
    </>
  );
}
