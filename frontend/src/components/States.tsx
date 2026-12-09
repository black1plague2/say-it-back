import { AlertTriangle, Inbox } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../lib/api";

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite">
      <p className="quiet-line">{label}…</p>
      <div className="skel" style={{ height: 14, width: "60%", marginBottom: 12 }} />
      <div className="skel" style={{ height: 14, width: "42%", marginBottom: 12 }} />
      <div className="skel" style={{ height: 14, width: "52%" }} />
    </div>
  );
}

export function ErrorBox({ error, onRetry, title = "Something went wrong", children }: { error: Error | string; onRetry?: () => void; title?: string; children?: ReactNode }) {
  const status = error instanceof ApiError ? error.status : 0;
  const resting = status === 503 && /resting/.test(error instanceof Error ? error.message : "");
  const limited = status === 429;
  return (
    <div className="state err" role="alert">
      <h2>{resting ? "The live demo is resting" : limited ? "Slow down a little" : title}</h2>
      <p>{typeof error === "string" ? error : error.message}</p>
      {(resting || limited) && <p><Link to="/replay">Watch the sample session</Link></p>}
      {children}
      {onRetry && !resting && <button className="btn secondary" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state">
      <Inbox aria-hidden="true" />
      <h2>{title}</h2>
      {children}
    </div>
  );
}

export function EmergencyBanner({ text }: { text: string }) {
  return (
    <div className="banner" role="alert">
      <AlertTriangle size={24} aria-hidden="true" />
      <div><strong>This may be an emergency</strong>{text}</div>
    </div>
  );
}

export const SyntheticTag = () => <span className="tag syn" title="All names, plans and replies are made up">Synthetic data</span>;
