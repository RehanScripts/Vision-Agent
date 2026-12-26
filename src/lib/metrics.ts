import type { MetricAverages } from "./sessionStore";

type ScoreKey = Exclude<keyof MetricAverages, "words_per_minute">;

/**
 * One colour per score, everywhere. This order and these hues are checked for
 * colour-blind separation and contrast on the dark background.
 */
export const SCORES: Array<{ key: ScoreKey; label: string; color: string }> = [
  { key: "eye_contact", label: "Eye contact", color: "#16A34A" },
  { key: "posture_score", label: "Posture", color: "#8B5CF6" },
  { key: "facial_engagement", label: "Engagement", color: "#D97706" },
  { key: "head_stability", label: "Head stability", color: "#0EA5E9" },
];

export const PACE_COLOR = "#4F8CFF";
export const GOOD_PACE: [number, number] = [110, 160];

export function formatDuration(seconds: number): string {
  const total = Math.round(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

/** "–" for anything that couldn't be measured. */
export function show(value: number | null | undefined, unit = ""): string {
  return value === null || value === undefined ? "–" : `${Math.round(value)}${unit}`;
}
