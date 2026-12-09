import type { Level } from "../types";
import { LEVEL_LABEL } from "../lib/levels";

export type GlyphKind = Level | "pending";

/** Short names for tight places (counts, legends). The full label is LEVEL_LABEL. */
export const LEVEL_SHORT: Record<Level, string> = {
  unprompted: "Unprompted", after_cue: "After a cue", after_reteach: "After re-teach", not_yet: "Not yet",
};

/** Ladder glyphs: filled, three-quarter, half, ring with a dot. Shape plus colour, never colour alone. */
export function Glyph({ level, size = 22 }: { level: GlyphKind; size?: number }) {
  return (
    <span className={`lv lv-${level}`} aria-hidden="true">
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none">
        {level === "pending" ? (
          <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="2" strokeDasharray="3 3" />
        ) : (
          <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="2" />
        )}
        {level === "unprompted" && <circle className="glyph-fill" cx="12" cy="12" r="9" fill="currentColor" />}
        {level === "after_cue" && <path className="glyph-fill" d="M12 12V3A9 9 0 1 1 3 12Z" fill="currentColor" />}
        {level === "after_reteach" && <path className="glyph-fill" d="M12 3A9 9 0 0 1 12 21Z" fill="currentColor" />}
        {level === "not_yet" && <circle cx="12" cy="12" r="3" fill="currentColor" />}
      </svg>
    </span>
  );
}

/** Glyph plus its text label. */
export function LevelBadge({ level, short = false }: { level: Level; short?: boolean }) {
  return (
    <span className={`lvl lv-${level}`}>
      <Glyph level={level} size={18} />
      <span className="lv-text">{short ? LEVEL_SHORT[level] : LEVEL_LABEL[level]}</span>
    </span>
  );
}
