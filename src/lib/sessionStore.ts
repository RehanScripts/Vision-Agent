/**
 * Finished sessions and settings, kept in this browser's localStorage.
 *
 * Reads go through `useSessions` / `useSettings`, which render the empty state
 * on the server and fill in on the client, so hydration always matches.
 */

import { useSyncExternalStore } from "react";
import { DEFAULT_SCENARIO, findScenario } from "./scenarios";

// ── Types ───────────────────────────────────────────────────────────────────

/** Averages over a session. null = it couldn't be measured, which is not 0. */
export interface MetricAverages {
  eye_contact: number | null;
  head_stability: number | null;
  posture_score: number | null;
  facial_engagement: number | null;
  words_per_minute: number | null;
}

export interface TimelinePoint extends MetricAverages {
  /** Seconds since the start. */
  time: number;
}

export type SessionSource = "live" | "demo" | "upload";

export interface StoredSession {
  id: string;
  title: string;
  scenario: string | null;
  source: SessionSource;
  /** ISO timestamp of when it was saved. */
  date: string;
  durationSeconds: number;
  /** 0–100, or null if the camera never saw a face. */
  score: number | null;
  metrics: MetricAverages;
  /** Total for the session. null for uploads, which have no transcript. */
  fillerWords: number | null;
  timeline: TimelinePoint[];
}

export interface UserSettings {
  cameraOnJoin: boolean;
  interruptions: boolean;
  scenario: string;
}

export const DEFAULT_SETTINGS: UserSettings = {
  cameraOnJoin: true,
  interruptions: true,
  scenario: DEFAULT_SCENARIO.name,
};

// ── Storage ─────────────────────────────────────────────────────────────────

const SESSIONS_KEY = "speakai_sessions_v2";
const SETTINGS_KEY = "speakai_settings_v2";
const MAX_SESSIONS = 100;

const listeners = new Set<() => void>();
const cache = new Map<string, { raw: string | null; value: unknown }>();

/** Returns the same object until the stored text changes, as React requires. */
function read<T>(key: string, parse: (value: unknown) => T): T {
  let raw: string | null = null;
  try {
    raw = localStorage.getItem(key);
  } catch {
    // storage is blocked, e.g. by a privacy setting
  }
  const hit = cache.get(key);
  if (hit && hit.raw === raw) return hit.value as T;

  let parsed: unknown = null;
  try {
    parsed = raw ? JSON.parse(raw) : null;
  } catch {
    // damaged entry: treat it as empty
  }
  const value = parse(parsed);
  cache.set(key, { raw, value });
  return value;
}

/** Returns false if the browser refused, e.g. because storage is full. */
function write(key: string, value: unknown): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  } finally {
    listeners.forEach((notify) => notify());
  }
}

function subscribe(notify: () => void): () => void {
  listeners.add(notify);
  window.addEventListener("storage", notify); // other tabs
  return () => {
    listeners.delete(notify);
    window.removeEventListener("storage", notify);
  };
}

// ── Sessions ────────────────────────────────────────────────────────────────

const NO_SESSIONS: StoredSession[] = [];

export function getSessions(): StoredSession[] {
  return read(SESSIONS_KEY, (v) => (Array.isArray(v) ? (v as StoredSession[]) : NO_SESSIONS));
}

export function addSession(session: Omit<StoredSession, "id" | "date">): void {
  const saved: StoredSession = {
    ...session,
    // crypto.randomUUID only exists on https and localhost
    id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`,
    date: new Date().toISOString(),
  };
  let sessions = [saved, ...getSessions()].slice(0, MAX_SESSIONS);
  // Storage full: make room by dropping the oldest until it fits.
  while (!write(SESSIONS_KEY, sessions) && sessions.length > 1) {
    sessions = sessions.slice(0, Math.floor(sessions.length / 2));
  }
}

export function deleteSession(id: string): void {
  write(SESSIONS_KEY, getSessions().filter((s) => s.id !== id));
}

export function clearSessions(): void {
  write(SESSIONS_KEY, []);
}

/** null while rendering on the server or hydrating. */
export function useSessions(): StoredSession[] | null {
  return useSyncExternalStore(subscribe, getSessions, () => null);
}

// ── Settings ────────────────────────────────────────────────────────────────

export function getSettings(): UserSettings {
  return read(SETTINGS_KEY, (v) => {
    const stored = { ...DEFAULT_SETTINGS, ...(v as Partial<UserSettings> | null) };
    return findScenario(stored.scenario) ? stored : { ...stored, scenario: DEFAULT_SCENARIO.name };
  });
}

export function saveSettings(settings: UserSettings): void {
  write(SETTINGS_KEY, settings);
}

export function useSettings(): UserSettings {
  return useSyncExternalStore(subscribe, getSettings, () => DEFAULT_SETTINGS);
}
