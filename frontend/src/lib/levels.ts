import type { Level } from "../types";

export const LEVEL_LABEL: Record<Level, string> = {
  unprompted: "Said unprompted",
  after_cue: "Said after a cue",
  after_reteach: "Said after re-teaching",
  not_yet: "Not yet",
};
export const LEVEL_ORDER: Level[] = ["unprompted", "after_cue", "after_reteach", "not_yet"];
export const KIND_LABEL: Record<string, string> = { medicine: "Medicine", red_flag: "Warning sign", follow_up: "Follow-up" };

export const pct = (n: number, digits = 0) => `${(n * 100).toFixed(digits)}%`;
