import { Link } from "react-router-dom";
import { ArrowRight, ListChecks, Play, Repeat, ScanSearch } from "lucide-react";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";
import { pct } from "../lib/levels";
import { Glyph, type GlyphKind } from "../components/Level";
import { Orb } from "../components/Orb";
import { SyntheticTag } from "../components/States";

const DEMO: GlyphKind[] = ["unprompted", "after_cue", "unprompted", "after_reteach", "not_yet"];

/** A small, live picture of the session stage. */
function MiniStage() {
  return (
    <div className="mini" role="img" aria-label="The session stage: a pulsing orb, a row of progress pills, and the patient's last words marked Not yet.">
      <div className="mini-top" aria-hidden="true">
        <ol className="ladder">
          {DEMO.map((lv, i) => (
            <li key={i} className={`pill fill${i === DEMO.length - 1 ? " cur" : ""}`} style={{ "--i": i } as React.CSSProperties}>
              <Glyph level={lv} size={18} /><span>{i + 1}</span>
            </li>
          ))}
        </ol>
      </div>
      <Orb state="speaking" size={150} />
      <div className="mini-q" aria-hidden="true">
        <p><mark>I still think a normal painkiller is fine.</mark></p>
        <div className="mini-bot">
          <span className="not-yet"><Glyph level="not_yet" size={18} />Not yet</span>
          <SyntheticTag />
        </div>
      </div>
    </div>
  );
}

export function Landing() {
  const ev = useAsync(api.evaluation, []);
  const a0 = ev.data?.summary.all;
  const live = ev.data?.echo_v2?.dev?.original_180_live_metrics;
  const a = a0 && live ? { ...a0, ours_pass: live } : a0;
  const b = a?.baseline_pass;
  const vague = (x?: typeof b) => x?.by_label?.partial;
  const nums = [
    { v: a ? pct(a.ours_pass.accuracy, 1) : "96.7%", k: `agreement · baseline ${b ? pct(b.accuracy, 1) : "76.7%"}` },
    { v: a ? `${a.ours_pass.parrot_caught.caught}/${a.ours_pass.parrot_caught.n}` : "30/30", k: `word-for-word echoes caught · baseline ${b ? `${b.parrot_caught.caught}/${b.parrot_caught.n}` : "2/30"}` },
    { v: a && vague(a.ours_pass) ? `${vague(a.ours_pass)!.passed}/${vague(a.ours_pass)!.n}` : "1/30", k: `vague answers passed · baseline ${vague(b) ? `${vague(b)!.passed}/${vague(b)!.n}` : "14/30"}` },
  ];  return (
    <>
      <section className="hero" aria-labelledby="h">
        <div>
          <h1 id="h">“Yes, I understand” is not proof.</h1>
          <p className="lede">A voice check that shows the nurse what didn't land.</p>
          <div className="row acts">
            <Link className="btn big" to="/replay"><Play size={20} aria-hidden="true" />Watch a session</Link>
            <Link className="btn big secondary" to="/plans">Try it</Link>
          </div>
        </div>
        <MiniStage />
      </section>
      <ul className="feats stagger">
        <li><Repeat size={28} aria-hidden="true" /><h2>Repeat ≠ use</h2><p>It asks what to do, not what was said.</p></li>
        <li><ListChecks size={28} aria-hidden="true" /><h2>A ladder, not pass/fail</h2><p>See how much help each point took.</p></li>
        <li><ScanSearch size={28} aria-hidden="true" /><h2>Shows its own errors</h2><p>Every grader miss is on the page.</p></li>
      </ul>
      <Link className="nums" to="/evaluation" aria-label="See the evaluation: 96.7 percent agreement against 76.7 for a baseline, 30 of 30 echoes caught against 2, 1 of 30 vague answers passed against 14">
        {nums.map((n) => <div key={n.k}><b>{n.v}</b><span>{n.k}</span></div>)}
        <span className="go">See the evidence <ArrowRight size={18} aria-hidden="true" /></span>
      </Link>
    </>
  );
}
