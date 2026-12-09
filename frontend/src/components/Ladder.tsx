import type { PointStatus } from "../types";
import { Glyph, LEVEL_SHORT } from "./Level";
import { LEVEL_LABEL } from "../lib/levels";

const stageText = (s: PointStatus) =>
  s.stage === "apply" ? "what would you do" : s.stage === "say_back" ? "say it back" : "explaining";
const stateText = (s: PointStatus) =>
  s.state === "done" && s.level ? LEVEL_LABEL[s.level] : s.state === "active" ? `now: ${stageText(s)}` : "not started";

/** One pill per plan point. Fills in as points finish; the current one is outlined. */
export function Ladder({ statuses }: { statuses: PointStatus[] }) {
  return (
    <ol className="ladder" aria-live="polite" aria-label="Plan points">
      {statuses.map((s, i) => {
        const done = s.state === "done" && s.level;
        return (
          <li key={`${s.id}-${s.state}-${s.level}`} className={`pill${s.state === "active" ? " cur" : ""}${done ? " done" : ""}`}
            aria-label={`Point ${i + 1}, ${s.title}: ${stateText(s)}`} aria-current={s.state === "active" ? "step" : undefined}
            title={done && s.level ? `${s.title}: ${LEVEL_SHORT[s.level]}` : s.title}>
            <Glyph level={done && s.level ? s.level : "pending"} size={20} />
            <span aria-hidden="true">{i + 1}</span>
            <span className="pt-name" aria-hidden="true">{s.title}</span>
          </li>
        );
      })}
    </ol>
  );
}
