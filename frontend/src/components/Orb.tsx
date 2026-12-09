import { forwardRef } from "react";

export type OrbState = "idle" | "listening" | "speaking" | "thinking";

/**
 * The helper. A flat disc and three thin rings (no glow, no gradient).
 * idle: breathes. listening: rings follow --lvl (set on this element by the mic loop).
 * speaking: rings ripple. thinking: a quick breath. Reduced motion: static, plus a level bar while listening.
 */
export const Orb = forwardRef<HTMLDivElement, { state: OrbState; size?: number }>(function Orb({ state, size }, ref) {
  return (
    <div className="orb" data-state={state} ref={ref} aria-hidden="true" style={size ? ({ "--orb": `${size}px` } as React.CSSProperties) : undefined}>
      <i className="ring r3" /><i className="ring r2" /><i className="ring r1" /><i className="disc" />
      <span className="orb-bar"><b /></span>
    </div>
  );
});
