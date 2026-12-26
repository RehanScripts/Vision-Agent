"use client";

import { useEffect, useState } from "react";
import { API_URL } from "@/lib/config";

export interface BackendHealth {
  /** null until the first check finishes */
  online: boolean | null;
  liveAvailable: boolean;
  missingKeys: string[];
}

const UNKNOWN: BackendHealth = { online: null, liveAvailable: false, missingKeys: [] };
const POLL_MS = 10_000;

/** Is the backend running, and can it do live sessions? */
export function useBackendHealth(): BackendHealth {
  const [health, setHealth] = useState(UNKNOWN);

  useEffect(() => {
    let cancelled = false;
    const check = async () => {
      let next: BackendHealth = { ...UNKNOWN, online: false };
      try {
        const response = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(5000) });
        const body = await response.json();
        next = { online: true, liveAvailable: body.live_available, missingKeys: body.missing_keys };
      } catch {
        // offline
      }
      if (!cancelled) setHealth(next);
    };
    void check();
    const timer = setInterval(check, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  return health;
}
