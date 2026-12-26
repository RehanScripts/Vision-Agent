import { mean } from "./analytics";
import type { MetricAverages, StoredSession, TimelinePoint } from "./sessionStore";
import type { SpeakingMetrics } from "./types";

const MAX_POINTS = 120;
const MIN_DURATION_S = 5;

/**
 * Averages a stream of readings into something worth storing. The first
 * version saved whatever the numbers happened to be when you pressed Stop.
 */
export class SessionRecorder {
  private readonly startedAt: number;
  private readonly readings: Array<{ time: number; values: MetricAverages }> = [];
  private fillerWords = 0;

  constructor(private readonly now: () => number = Date.now) {
    this.startedAt = now();
  }

  add(m: SpeakingMetrics): void {
    this.fillerWords = m.filler_words;
    this.readings.push({
      time: (this.now() - this.startedAt) / 1000,
      values: {
        eye_contact: m.face_detected ? m.eye_contact : null,
        head_stability: m.face_detected ? m.head_stability : null,
        facial_engagement: m.face_detected ? m.facial_engagement : null,
        posture_score: m.pose_detected ? m.posture_score : null,
        words_per_minute: m.words_per_minute || null,
      },
    });
  }

  /** null if the session was too short to say anything about. */
  finish(): Pick<
    StoredSession,
    "durationSeconds" | "score" | "metrics" | "fillerWords" | "timeline"
  > | null {
    const durationSeconds = Math.round((this.now() - this.startedAt) / 1000);
    if (durationSeconds < MIN_DURATION_S || this.readings.length === 0) return null;
    const metrics = average(this.readings.map((r) => r.values));
    return {
      durationSeconds,
      metrics,
      score: scoreOf(metrics),
      fillerWords: this.fillerWords,
      timeline: this.timeline(durationSeconds),
    };
  }

  private timeline(duration: number): TimelinePoint[] {
    const step = Math.max(2, Math.ceil(duration / MAX_POINTS));
    const buckets = new Map<number, MetricAverages[]>();
    for (const { time, values } of this.readings) {
      const start = Math.floor(time / step) * step;
      buckets.set(start, [...(buckets.get(start) ?? []), values]);
    }
    return [...buckets].map(([time, values]) => ({ time, ...average(values) }));
  }
}

function average(items: MetricAverages[]): MetricAverages {
  const of = (key: keyof MetricAverages) => {
    const value = mean(items.map((i) => i[key]));
    return value === null ? null : Math.round(value * 10) / 10;
  };
  return {
    eye_contact: of("eye_contact"),
    head_stability: of("head_stability"),
    posture_score: of("posture_score"),
    facial_engagement: of("facial_engagement"),
    words_per_minute: of("words_per_minute"),
  };
}

/** The overall score is the plain average of the four visual scores. */
export function scoreOf(m: MetricAverages): number | null {
  const value = mean([m.eye_contact, m.head_stability, m.posture_score, m.facial_engagement]);
  return value === null ? null : Math.round(value);
}
