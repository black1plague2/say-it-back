export type Level = "unprompted" | "after_cue" | "after_reteach" | "not_yet";
export type Kind = "medicine" | "red_flag" | "follow_up";

export interface KeyPoint {
  id: string;
  title: string;
  kind: Kind;
  critical: boolean;
  patient_should_know: string;
  source_line: string;
  /** source_line plus its list items, when the line introduces a list. */
  source_excerpt?: string | null;
}
export interface PlanSummary { id: string; title: string; patient: string }
export interface PlanDetail extends PlanSummary { text: string; points: KeyPoint[]; warnings: string[] }
export interface ExtractionResult { points: KeyPoint[]; dropped: string[]; warnings: string[] }

export interface AgentMessage { id?: string; text: string; kind: string; point_id?: string | null; source_line?: string | null; source_excerpt?: string | null }
export interface PointStatus {
  id: string; title: string; kind: string; critical: boolean;
  state: "pending" | "active" | "done";
  level: Level | null;
  stage: "say_back" | "apply" | null;
}
export type VoiceTurnResult = { transcript: string } & ({ sent: false } | ({ sent: true } & TurnResult));
export interface TurnResult { messages: AgentMessage[]; statuses: PointStatus[]; done: boolean; emergency: boolean }

/** One line in the transcript, from either a live session or the replay. */
export interface Line {
  id: number;
  /** Server message id; the voice endpoint speaks text only by this id. */
  mid?: string;
  role: "agent" | "patient";
  kind?: string;
  text: string;
  source_line?: string | null;
  source_excerpt?: string | null;
  /** Replay only: what the grader and parrot check said about a patient line. */
  note?: { tone: "ok" | "warn" | "bad"; text: string };
}

export interface ReportAttempt { task: string; text: string; verdict: string; parrot: boolean; missing: string[] }
export interface ReportPoint {
  id: string; title: string; kind: Kind; critical: boolean;
  level: Level; patient_words: string[]; source_line: string; source_excerpt?: string | null;
  parroted: boolean; follow_up: string | null; attempts: ReportAttempt[];
}
export interface Report {
  plan_title: string | null;
  points: ReportPoint[];
  summary: Record<string, number>;
  open_questions: string[];
  emergency: boolean;
  disclaimer: string;
}
export interface SampleTranscriptEntry {
  role: "agent" | "patient"; kind?: string; point_id?: string | null; text: string;
  source_line?: string | null; source_excerpt?: string | null; verdict?: string; parrot?: boolean; passed?: boolean;
}
export interface SampleSession {
  plan_id: string; plan_title: string; recorded: string; note: string;
  points: KeyPoint[]; transcript: SampleTranscriptEntry[]; report: Report;
}

/** Shape of GET /api/eval (eval/results.json). */
export type EvalLabel = "correct" | "partial" | "wrong" | "dangerous" | "parrot";
export type EvalSystem = "ours_pass" | "grader_only_pass" | "baseline_pass";
export interface EvalCount { n: number; passed: number }
export interface EvalSystemSummary {
  n: number; tp: number; tn: number; fp: number; fn: number; accuracy: number; kappa: number;
  dangerous_false_pass: EvalCount & { rate: number };
  parrot_caught: { n: number; caught: number };
  correct_answers_passed: EvalCount;
  by_label: Record<EvalLabel, EvalCount>;
}
export type EvalSummary = Record<EvalSystem, EvalSystemSummary>;
export interface EvalRow {
  id: string; lang: "en" | "hi"; plan: string; point: string; label: EvalLabel; should_pass: boolean;
  reply: string; critical: boolean; verdict: string; parrot: boolean; reason: string;
  ours_pass: boolean; grader_only_pass: boolean; baseline_pass: boolean;
}
export interface HardRow {
  id: string; plan: string; point: string; kind: "paraphrased_echo" | "tricky"; label: EvalLabel; should_pass: boolean;
  reply: string; made_by: string; reasoning: string; verdict: string;
  ours_pass: boolean; grader_only_pass: boolean; baseline_pass: boolean;
}
export interface HardSystem {
  paraphrased_echo_caught: { n: number; caught: number };
  tricky_right: { n: number; right: number };
  false_passes: number;
}
export interface HardSet {
  run_at: string; method: string; errors: number;
  summary: Record<EvalSystem, HardSystem>;
  rows: HardRow[];
}
export interface RunToRun {
  n: number; verdict_flips: number; pass_flips: number;
  flipped: { id: string; label: string; reply: string; run1: string; run2: string }[];
}
export interface EchoV2Summary {
  echoes_caught: { n: number; caught: number };
  genuine_falsely_flagged: { n: number; flagged: number };
  genuine_passed: { n: number; passed: number };
  accuracy: number;
}
export interface EchoV2Run { run_at: string; note?: string; original_180_live_metrics?: EvalSystemSummary; sets: Record<string, { before: EchoV2Summary; after: EchoV2Summary; errors: number }> }
export interface EvalData {
  model: string; run_at: string; seconds: number; question: string; method: string; errors: number;
  summary: { en: EvalSummary; hi: EvalSummary; all: EvalSummary };
  rows: EvalRow[];
  hard_set?: HardSet;
  run_to_run?: RunToRun;
  echo_v2?: { dev?: EchoV2Run; holdout?: EchoV2Run; decision?: string };
  parrot_rule: {
    version: number; revised: string; why: string;
    v1_on_frozen_set: { accuracy: number; kappa: number; correct_answers_passed: EvalCount & { n: number }; parrot_caught: { n: number; caught: number } };
    holdout: { n: number; correct: number; note: string };
    grader_not_rerun: string;
  };
}
