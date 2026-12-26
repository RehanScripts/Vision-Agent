import { beforeEach, describe, expect, it, vi } from "vitest";
import { computeAnalytics, insights } from "./analytics";
import { SessionRecorder } from "./sessionRecorder";
import { addSession, deleteSession, getSessions, getSettings, saveSettings, type StoredSession } from "./sessionStore";
import type { SpeakingMetrics } from "./types";

function reading(change: Partial<SpeakingMetrics> = {}): SpeakingMetrics {
  return {
    eye_contact: 80,
    head_stability: 80,
    posture_score: 80,
    facial_engagement: 80,
    attention_intensity: 80,
    filler_words: 0,
    words_per_minute: 130,
    face_detected: true,
    pose_detected: true,
    timestamp: 0,
    source: "mediapipe",
    ...change,
  };
}

function session(change: Partial<StoredSession> = {}): StoredSession {
  return {
    id: "x",
    title: "Session",
    scenario: null,
    source: "live",
    date: "2026-01-01T00:00:00Z",
    durationSeconds: 60,
    score: 80,
    metrics: {
      eye_contact: 80,
      head_stability: 80,
      posture_score: 80,
      facial_engagement: 80,
      words_per_minute: 130,
    },
    fillerWords: 2,
    timeline: [],
    ...change,
  };
}

describe("SessionRecorder", () => {
  function record(seconds: number, at: (second: number) => Partial<SpeakingMetrics>) {
    let now = 0;
    const recorder = new SessionRecorder(() => now);
    for (let s = 0; s < seconds; s++) {
      now = s * 1000;
      recorder.add(reading(at(s)));
    }
    now = seconds * 1000;
    return recorder.finish();
  }

  it("averages the session instead of keeping its last moment", () => {
    const result = record(10, (s) => ({ eye_contact: s < 5 ? 100 : 0 }));
    expect(result?.metrics.eye_contact).toBe(50);
  });

  it("ignores frames where the face was out of shot", () => {
    const result = record(10, (s) => (s < 5 ? {} : { face_detected: false, eye_contact: 0 }));
    expect(result?.metrics.eye_contact).toBe(80);
  });

  it("has no score for a voice-only session", () => {
    const result = record(10, () => ({ face_detected: false, pose_detected: false, filler_words: 4 }));
    expect(result?.score).toBeNull();
    expect(result?.metrics.words_per_minute).toBe(130);
    expect(result?.fillerWords).toBe(4);
  });

  it("drops sessions too short to mean anything", () => {
    expect(record(3, () => ({}))).toBeNull();
  });

  it("keeps long timelines small", () => {
    expect(record(3600, () => ({}))!.timeline.length).toBeLessThanOrEqual(120);
  });
});

describe("computeAnalytics", () => {
  it("measures fillers per minute, not per session", () => {
    const a = computeAnalytics([session({ durationSeconds: 120, fillerWords: 6 })]);
    expect(a.fillersPerMinute).toBe(3);
  });

  it("leaves uploads out of the speech numbers", () => {
    const upload = session({ source: "upload", durationSeconds: 600, fillerWords: null });
    upload.metrics = { ...upload.metrics, words_per_minute: null };
    const a = computeAnalytics([upload, session({ fillerWords: 3 })]);
    expect(a.fillersPerMinute).toBe(3);
    expect(a.wpm).toBe(130);
  });

  it("never mixes demo numbers with real ones", () => {
    const demo = session({ source: "demo", score: 10 });
    expect(computeAnalytics([demo]).demoOnly).toBe(true);
    const mixed = computeAnalytics([demo, session({ score: 90 })]);
    expect(mixed.demoOnly).toBe(false);
    expect(mixed.score).toBe(90);
  });

  it("compares the last five sessions with the five before", () => {
    const scores = [90, 90, 90, 90, 90, 70, 70, 70, 70, 70].map((score) => session({ score }));
    expect(computeAnalytics(scores).scoreChange).toBe(20);
    expect(computeAnalytics(scores.slice(0, 9)).scoreChange).toBeNull();
  });

  it("only comments on what was measured", () => {
    const quiet = session({ fillerWords: null });
    quiet.metrics = { ...quiet.metrics, words_per_minute: null };
    expect(insights(computeAnalytics([quiet]))).toHaveLength(2);
  });
});

describe("storage", () => {
  let data: Record<string, string>;
  let limit: number;

  beforeEach(() => {
    data = {};
    limit = Infinity;
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => data[k] ?? null,
      setItem: (k: string, v: string) => {
        if (v.length > limit) throw new Error("QuotaExceededError");
        data[k] = v;
      },
    });
  });

  it("stores newest first and deletes by id", () => {
    addSession(session({ title: "first" }));
    addSession(session({ title: "second" }));
    expect(getSessions().map((s) => s.title)).toEqual(["second", "first"]);
    deleteSession(getSessions()[0].id);
    expect(getSessions().map((s) => s.title)).toEqual(["first"]);
  });

  it("returns a stable reference until something changes", () => {
    addSession(session());
    expect(getSessions()).toBe(getSessions());
  });

  it("makes room by dropping old sessions when storage is full", () => {
    for (let i = 0; i < 8; i++) addSession(session({ title: `${i}` }));
    limit = JSON.stringify(getSessions()).length;
    addSession(session({ title: "newest" }));
    expect(getSessions()[0].title).toBe("newest");
  });

  it("survives damaged data", () => {
    data.speakai_sessions_v2 = "{not json";
    data.speakai_settings_v2 = '{"scenario":"Deleted scenario"}';
    expect(getSessions()).toEqual([]);
    expect(getSettings().scenario).toBe("Free Practice");
    saveSettings({ ...getSettings(), interruptions: false });
    expect(getSettings().interruptions).toBe(false);
  });
});
