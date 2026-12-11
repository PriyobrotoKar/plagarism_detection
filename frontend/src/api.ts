// Thin client for the codeplag API (see backend/app/routes). The token is kept in localStorage.
export const API = "/api";

export interface Analysis {
  id: string; assignment_id: string | null; name: string; status: "queued" | "running" | "done" | "failed";
  progress: number; message: string; language: string | null; settings: Record<string, unknown>;
  created: string; finished: string | null; n_submissions: number; n_candidates: number; n_flagged: number;
  threshold: number | null; model: string | null; timings: Record<string, number>;
}
export interface Pair {
  id: number; a: string; b: string; probability: number; flagged: boolean; archive: boolean;
  features: Record<string, number>; decision: string | null;
}
export type Span = [number, number, number];
export interface Region { kind: "gst" | "ast" | "semantic"; a: Span[]; b: Span[]; size: number; label: string }
export interface Decision { id: number; decision: string; note: string; instructor: string; created: string }
export interface PairDetail extends Pair {
  analysis_id: string;
  evidence: { percentiles: Record<string, number>; shap: Record<string, number>; top_drivers: [string, number][]; regions: Region[] };
  decisions: Decision[]; a_files: { name: string; text: string }[] | null; b_files: { name: string; text: string }[] | null;
  threshold: number | null; calibrated: boolean; disclaimer: string;
}
export interface Cluster {
  id: number; number: number; members: string[]; edges: [string, string, number][]; mean_probability: number;
  density: number; source: string | null; source_reason: string;
}

// Calibrated probabilities never reach exactly 1; don't display them as if they did.
export const fmtP = (p: number) => (p >= 0.9995 ? ">0.999" : p.toFixed(3));

export const getToken = () => localStorage.getItem("codeplag-token") ?? "";
export const setToken = (t: string) => localStorage.setItem("codeplag-token", t);

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(API + path, { ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch { /* not JSON */ }
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

/** Opens the static HTML report in a new tab through a short-lived signed link (no token in the URL). */
export async function openReport(id: string) {
  const tab = window.open("", "_blank");  // opened synchronously so popup blockers allow it
  try {
    const { path } = await api<{ path: string }>(`/analyses/${id}/report-link`, { method: "POST" });
    if (tab) { tab.opener = null; tab.location.href = API + path; } else window.location.href = API + path;
  } catch (e) {
    tab?.close();
    throw e;
  }
}
