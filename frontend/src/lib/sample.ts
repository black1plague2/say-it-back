import { api } from "./api";
import { useAsync } from "./useAsync";
import type { SampleSession } from "../types";

let cached: Promise<SampleSession> | null = null;
const load = () => (cached ??= api.sample().catch((e) => { cached = null; throw e; }));
export const useSample = () => useAsync(load, []);
