import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Level, Line, PointStatus, SampleSession } from "../types";
import type { SessionView } from "./transport";

/** Turns the recorded transcript into the same view the live Session screen uses. */
function viewAt(sample: SampleSession, count: number): SessionView {
  const shown = sample.transcript.slice(0, count);
  const order = sample.points.map((p) => p.id);
  const levelOf = Object.fromEntries(sample.report.points.map((p) => [p.id, p.level])) as Record<string, Level>;
  const closed = shown.some((t) => t.kind === "closing");
  const curId = [...shown].reverse().find((t) => t.point_id)?.point_id ?? null;
  const curIdx = curId ? order.indexOf(curId) : -1;
  const stageFor = (id: string): "say_back" | "apply" | null => {
    const k = [...shown].reverse().find((t) => t.point_id === id && (t.kind === "say_back" || t.kind === "apply"));
    return (k?.kind as "say_back" | "apply") ?? null;
  };
  const statuses: PointStatus[] = sample.points.map((p, i) => {
    const done = closed || (curIdx >= 0 && i < curIdx);
    const active = !done && i === curIdx;
    return {
      id: p.id, title: p.title, kind: p.kind, critical: p.critical,
      state: done ? "done" : active ? "active" : "pending",
      level: done ? levelOf[p.id] ?? "not_yet" : null,
      stage: active ? stageFor(p.id) : null,
    };
  });
  const lines: Line[] = shown.map((t, i) => {
    const l: Line = { id: i, role: t.role, kind: t.kind, text: t.text, source_line: t.source_line, source_excerpt: t.source_excerpt };
    if (t.role === "patient") {
      if (t.parrot) l.note = { tone: "warn", text: "Parrot check: this repeats the wording it was given, so it does not count." };
      else if (t.verdict === "dangerous") l.note = { tone: "bad", text: "Grader: could be unsafe. Not a pass." };
      else if (t.passed) l.note = { tone: "ok", text: "Grader: understood, in the patient's own words." };
      else if (t.verdict) l.note = { tone: "warn", text: "Grader: not enough yet." };
    }
    return l;
  });
  return { lines, statuses, done: closed, emergency: false, busy: false, error: null, planTitle: sample.plan_title };
}

export const SPEEDS = [1, 2, 4] as const;

export function useReplayTransport(sample: SampleSession) {
  const total = sample.transcript.length;
  const [count, setCount] = useState(1);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState<number>(1);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (!playing || count >= total) return;
    const nextEntry = sample.transcript[count];
    const base = nextEntry.role === "patient" ? 2200 : 1500;
    timer.current = window.setTimeout(() => setCount((c) => Math.min(total, c + 1)), base / speed);
    return () => window.clearTimeout(timer.current);
  }, [playing, count, speed, total, sample]);

  const finished = count >= total;
  useEffect(() => { if (finished) setPlaying(false); }, [finished]);

  const view = useMemo(() => viewAt(sample, count), [sample, count]);
  const toggle = useCallback(() => { if (finished) { setCount(1); setPlaying(true); } else setPlaying((p) => !p); }, [finished]);
  const step = useCallback(() => { setPlaying(false); setCount((c) => Math.min(total, c + 1)); }, [total]);
  const restart = useCallback(() => { setCount(1); setPlaying(true); }, []);
  return { view, playing, speed, setSpeed, toggle, step, restart, finished, position: count, total };
}
