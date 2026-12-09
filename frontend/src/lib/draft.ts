import type { KeyPoint } from "../types";

export interface Draft { title: string; text: string; points: KeyPoint[]; warnings: string[] }
const KEY = "sib:draft";

export const saveDraft = (d: Draft) => sessionStorage.setItem(KEY, JSON.stringify(d));
export function loadDraft(): Draft | null {
  try { const r = sessionStorage.getItem(KEY); return r ? (JSON.parse(r) as Draft) : null; } catch { return null; }
}
