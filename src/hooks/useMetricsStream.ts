"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { WS_URL } from "@/lib/config";
import type {
  ChatMessage,
  CoachingFeedback,
  ConversationState,
  SpeakingMetrics,
  SystemStatus,
  TranscriptEntry,
} from "@/lib/types";

export type ConnectionStatus = "connecting" | "connected" | "reconnecting";
export type SessionStatus = "idle" | "starting" | "active" | "demo";

interface SessionData {
  metrics: SpeakingMetrics | null;
  feedback: CoachingFeedback[]; // newest first
  chat: ChatMessage[];
  transcript: TranscriptEntry[];
  conversation: ConversationState | null;
  system: SystemStatus | null;
}

const EMPTY: SessionData = {
  metrics: null,
  feedback: [],
  chat: [],
  transcript: [],
  conversation: null,
  system: null,
};

const PING_MS = 15_000;
const MAX_RETRY_MS = 15_000;

/**
 * The WebSocket to the backend: one connection, at most one session on it.
 * Reconnects by itself. A session doesn't survive a dropped connection,
 * because the backend ends it as soon as the socket closes.
 */
export function useMetricsStream() {
  const [connection, setConnection] = useState<ConnectionStatus>("connecting");
  const [session, setSession] = useState<SessionStatus>("idle");
  const [data, setData] = useState<SessionData>(EMPTY);
  const [notice, setNotice] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    let disposed = false;
    let retries = 0;
    let current: SessionStatus = "idle";
    let retryTimer: ReturnType<typeof setTimeout>;
    let pingTimer: ReturnType<typeof setInterval>;

    const setStatus = (next: SessionStatus) => {
      current = next;
      setSession(next);
    };
    const patch = (change: (d: SessionData) => Partial<SessionData>) =>
      setData((d) => ({ ...d, ...change(d) }));

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- typed by `type`, see lib/types.ts
    const handle = (type: string, payload: any) => {
      switch (type) {
        case "metrics":
          return patch(() => ({ metrics: payload }));
        case "feedback":
          return patch((d) => ({ feedback: [payload, ...d.feedback].slice(0, 20) }));
        case "chat":
          return patch((d) => ({ chat: [...d.chat, payload].slice(-200) }));
        case "transcript":
          return patch((d) => ({ transcript: [...d.transcript, payload].slice(-500) }));
        case "conversation_state":
          return patch(() => ({ conversation: payload }));
        case "system_status":
          return patch(() => ({ system: payload }));
        case "session_starting":
          setData(EMPTY);
          setNotice(null);
          return setStatus("starting");
        case "session_started":
          return setStatus("active");
        case "demo_started":
          setData(EMPTY);
          setNotice(null);
          return setStatus("demo");
        case "session_stopped":
          // The conversation stays on screen so it can be read afterwards.
          patch(() => ({ metrics: null, conversation: null, system: null }));
          if (payload.reason) setNotice(payload.reason);
          return setStatus("idle");
        case "session_failed":
          setNotice(payload.message);
          return setStatus("idle");
        case "error":
          return setNotice(payload.message);
      }
    };

    const open = () => {
      const socket = new WebSocket(WS_URL);
      socketRef.current = socket;

      socket.onopen = () => {
        if (disposed) return;
        retries = 0;
        setConnection("connected");
        pingTimer = setInterval(() => socket.send('{"type":"ping"}'), PING_MS);
      };
      socket.onmessage = (event) => {
        if (disposed) return;
        const message = JSON.parse(event.data);
        handle(message.type, message.data);
      };
      socket.onclose = () => {
        clearInterval(pingTimer);
        if (disposed) return;
        setConnection("reconnecting");
        if (current !== "idle") {
          setNotice("The connection to the server was lost, so the session ended.");
        }
        setStatus("idle");
        patch(() => ({ metrics: null, conversation: null, system: null }));
        retryTimer = setTimeout(open, Math.min(1000 * 2 ** retries++, MAX_RETRY_MS));
      };
    };

    open();
    return () => {
      disposed = true;
      clearTimeout(retryTimer);
      clearInterval(pingTimer);
      socketRef.current?.close();
    };
  }, []);

  const send = useCallback((message: Record<string, unknown>) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
  }, []);

  const startSession = useCallback(
    (options: { callId: string; scenario: string; interruptions: boolean }) =>
      send({
        type: "start_session",
        call_id: options.callId,
        scenario: options.scenario,
        interruptions: options.interruptions,
      }),
    [send],
  );
  const startDemo = useCallback(() => send({ type: "start_demo" }), [send]);
  const stopSession = useCallback(() => send({ type: "stop_session" }), [send]);
  const sendMessage = useCallback((text: string) => send({ type: "send_message", text }), [send]);

  return { connection, session, notice, ...data, startSession, startDemo, stopSession, sendMessage };
}
