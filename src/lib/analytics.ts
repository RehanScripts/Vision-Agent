import type { StoredSession } from "./sessionStore";

export interface Analytics {
  sessionCount: number;
  totalMinutes: number;
  score: number | null;
  /** Latest five sessions against the five before. null until there are enough. */
  scoreChange: number | null;
  wpm: number | null;
  eyeContact: number | null;
  posture: number | null;
  fillersPerMinute: number | null;
  /** Demo numbers are only used while there is nothing real to show. */
  demoOnly: boolean;
  /** Up to ten latest sessions, oldest first. */
  trend: StoredSession[];
}

/** Average of the values that exist, or null if none do. */
export function mean(values: Array<number | null | undefined>): number | null {
  const known = values.filter((v): v is number => typeof v === "number");
  return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
}

/** `sessions` is newest first, as stored. */
export function computeAnalytics(sessions: StoredSession[]): Analytics {
  const real = sessions.filter((s) => s.source !== "demo");
  const demoOnly = real.length === 0 && sessions.length > 0;
  const used = demoOnly ? sessions : real;

  const scored = used.filter((s) => s.score !== null).map((s) => s.score);
  const recent = mean(scored.slice(0, 5));
  const previous = scored.length >= 10 ? mean(scored.slice(5, 10)) : null;

  const withSpeech = used.filter((s) => s.fillerWords !== null && s.durationSeconds > 0);
  const speechMinutes = withSpeech.reduce((t, s) => t + s.durationSeconds, 0) / 60;
  const fillers = withSpeech.reduce((t, s) => t + (s.fillerWords ?? 0), 0);

  return {
    sessionCount: used.length,
    totalMinutes: used.reduce((t, s) => t + s.durationSeconds, 0) / 60,
    score: mean(scored),
    scoreChange: recent !== null && previous !== null ? Math.round(recent - previous) : null,
    wpm: mean(used.map((s) => s.metrics.words_per_minute)),
    eyeContact: mean(used.map((s) => s.metrics.eye_contact)),
    posture: mean(used.map((s) => s.metrics.posture_score)),
    fillersPerMinute: speechMinutes > 0 ? fillers / speechMinutes : null,
    demoOnly,
    trend: used.slice(0, 10).reverse(),
  };
}

export interface Insight {
  kind: "strength" | "improve";
  text: string;
}

export function insights(a: Analytics): Insight[] {
  const found: Insight[] = [];
  const add = (good: boolean, praise: string, advice: string) =>
    found.push(good ? { kind: "strength", text: praise } : { kind: "improve", text: advice });

  if (a.eyeContact !== null) {
    const value = Math.round(a.eyeContact);
    add(
      value >= 70,
      `You hold eye contact well, at ${value}% on average.`,
      `Eye contact averages ${value}%. Put a sticker next to your camera and talk to it.`,
    );
  }
  if (a.posture !== null) {
    const value = Math.round(a.posture);
    add(
      value >= 75,
      `Your posture is steady, at ${value}%.`,
      `Posture averages ${value}%. Level your shoulders and raise the camera to eye height.`,
    );
  }
  if (a.fillersPerMinute !== null) {
    const value = a.fillersPerMinute.toFixed(1);
    add(
      a.fillersPerMinute <= 3,
      `Filler words are under control, at ${value} per minute.`,
      `You use ${value} filler words per minute. Try a silent pause instead.`,
    );
  }
  if (a.wpm !== null) {
    const value = Math.round(a.wpm);
    add(
      value >= 110 && value <= 160,
      `Your pace of ${value} words per minute is easy to follow.`,
      value > 160
        ? `At ${value} words per minute you're hard to follow. Pause after each key point.`
        : `At ${value} words per minute you may lose energy. Aim for 120–150.`,
    );
  }
  return found;
}
