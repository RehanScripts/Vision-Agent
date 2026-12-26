/** Where the Python backend lives. Override with NEXT_PUBLIC_API_URL in .env. */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080").replace(/\/+$/, "");

export const WS_URL = `${API_URL.replace(/^http/, "ws")}/ws/metrics`;

export const REPO_URL = "https://github.com/RehanScripts/Vision-Agent";

/** The readable reason from a failed API response. */
export function errorFrom(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" ? detail : fallback;
}
