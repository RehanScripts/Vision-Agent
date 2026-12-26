"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  CallingState,
  SpeakerLayout,
  StreamCall,
  StreamTheme,
  StreamVideo,
  StreamVideoClient,
  useCallStateHooks,
  type Call,
} from "@stream-io/video-react-sdk";
import { AlertTriangle, Camera, CameraOff, Loader2, Mic, MicOff, Phone, PhoneOff, Video } from "lucide-react";
import { API_URL, errorFrom } from "@/lib/config";
import type { SystemStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

interface StreamCallPanelProps {
  /** False when the backend has no API keys, so joining can't work. */
  available: boolean;
  /** The scripted demo is running, which involves no call. */
  demo: boolean;
  cameraOnJoin: boolean;
  sessionActive: boolean;
  system: SystemStatus | null;
  /** The call the user is in, or null once they have left. */
  onCallChange: (callId: string | null) => void;
}

type Phase = "idle" | "joining" | "joined" | "error";

const randomId = () => Math.random().toString(36).slice(2, 10);

/** Stream's client throws connection errors whose message is a JSON string. */
function describeJoinError(error: unknown): string {
  const message = error instanceof Error ? error.message : "";
  try {
    const parsed = JSON.parse(message);
    return parsed.isWSFailure
      ? "Couldn't connect to Stream. Check your network and STREAM_API_KEY."
      : `Stream refused the connection: ${parsed.message}`;
  } catch {
    return message || "Couldn't join the call.";
  }
}

const joinButton =
  "inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-medium border transition-colors disabled:opacity-40 disabled:cursor-not-allowed";

export default function StreamCallPanel({
  available,
  demo,
  cameraOnJoin,
  sessionActive,
  system,
  onCallChange,
}: StreamCallPanelProps) {
  // A private room by default. With one shared name, two visitors would meet.
  const [callId, setCallId] = useState(() => `speakai-${randomId()}`);
  const [userId] = useState(() => `user-${randomId()}`);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const [connection, setConnection] = useState<{ client: StreamVideoClient; call: Call } | null>(null);
  const connectionRef = useRef<typeof connection>(null);

  const leave = useCallback(async () => {
    const current = connectionRef.current;
    connectionRef.current = null;
    setConnection(null);
    setPhase("idle");
    setError(null);
    onCallChange(null);
    if (!current) return;
    try {
      // The user may have left through the network dropping, not just the button.
      if (current.call.state.callingState !== CallingState.LEFT) await current.call.leave();
    } catch (e) {
      console.warn("Leaving the call failed", e);
    }
    await current.client.disconnectUser().catch(() => undefined);
  }, [onCallChange]);

  // Leave the call when the page is closed or navigated away from.
  useEffect(
    () => () => {
      const current = connectionRef.current;
      connectionRef.current = null;
      if (current) void current.call.leave().finally(() => current.client.disconnectUser());
    },
    [],
  );

  const join = async () => {
    setPhase("joining");
    setError(null);
    let client: StreamVideoClient | null = null;
    try {
      const response = await fetch(`${API_URL}/token?user_id=${userId}`);
      const body = await response.json();
      if (!response.ok) throw new Error(errorFrom(body, "Couldn't get a call token."));

      client = new StreamVideoClient({
        apiKey: body.api_key,
        user: { id: userId, name: "You" },
        token: body.token,
      });
      const call = client.call("default", callId);
      await call.join({ create: true });
      connectionRef.current = { client, call };
      setConnection({ client, call });
      setPhase("joined");

      const mic = call.microphone.enable();
      const camera = cameraOnJoin ? call.camera.enable() : call.camera.disable();
      const [micResult, cameraResult] = await Promise.allSettled([mic, camera]);
      if (micResult.status === "rejected") {
        setError("The coach can't hear you. Allow microphone access, then switch the microphone on below.");
      } else if (cameraResult.status === "rejected") {
        setError("No camera, so you'll be coached on speech only.");
      }
      onCallChange(callId);
    } catch (e) {
      void client?.disconnectUser();
      setPhase("error");
      setError(describeJoinError(e));
    }
  };

  const joined = phase === "joined" && connection;
  const validId = /^[A-Za-z0-9_-]{1,64}$/.test(callId);

  return (
    <div className="flex flex-col gap-3">
      <div className="relative w-full aspect-video rounded-2xl overflow-hidden border border-white/[0.08] bg-black/40">
        {joined ? (
          <StreamVideo client={connection.client}>
            <StreamCall call={connection.call}>
              <StreamTheme className="absolute inset-0">
                <SpeakerLayout participantsBarPosition="bottom" />
              </StreamTheme>
              <CallToolbar onLeave={leave} />
            </StreamCall>
          </StreamVideo>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 px-6 text-center">
            {phase === "joining" ? (
              <Loader2 className="w-8 h-8 text-[#4F8CFF] animate-spin" />
            ) : phase === "error" ? (
              <AlertTriangle className="w-8 h-8 text-[#EF4444]" />
            ) : (
              <Video className="w-8 h-8 text-white/30" />
            )}
            <p className="text-sm text-white/70 max-w-md">
              {phase === "joining"
                ? "Joining the call…"
                : phase === "error"
                  ? error
                  : demo
                    ? "Demo running. In a live session, you and the coach appear here."
                    : available
                      ? "Join the call, then start the session. The coach will join you."
                      : "Live coaching needs Stream and Gemini keys. The demo and video analysis work without any."}
            </p>
          </div>
        )}
        {joined && sessionActive && system && <PipelineBadges system={system} />}
      </div>

      <div className="flex items-center gap-3">
        <label className="flex-1 flex items-center gap-2 min-w-0">
          <span className="text-xs text-white/50 whitespace-nowrap">Call ID</span>
          <input
            value={callId}
            onChange={(e) => setCallId(e.target.value.trim())}
            disabled={phase === "joined" || phase === "joining"}
            aria-invalid={!validId}
            className="flex-1 min-w-0 rounded-lg bg-white/[0.04] border border-white/10 text-xs px-3 py-2 text-white/80 font-mono focus:outline-none focus:ring-2 focus:ring-[#4F8CFF]/40 disabled:opacity-50 aria-[invalid=true]:border-[#EF4444]/60"
          />
        </label>
        {joined ? (
          <button
            onClick={leave}
            className={cn(joinButton, "bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/20 hover:bg-[#EF4444]/25")}
          >
            <PhoneOff className="w-3.5 h-3.5" /> Leave call
          </button>
        ) : (
          <button
            onClick={join}
            disabled={!available || demo || phase === "joining" || !validId}
            className={cn(joinButton, "bg-[#4F8CFF]/15 text-[#4F8CFF] border-[#4F8CFF]/20 hover:bg-[#4F8CFF]/25")}
          >
            <Phone className="w-3.5 h-3.5" /> {phase === "error" ? "Try again" : "Join call"}
          </button>
        )}
      </div>
      {joined && error && <p className="text-xs text-[#F59E0B]">{error}</p>}
    </div>
  );
}

/** Microphone and camera switches. Also notices a call that ended by itself. */
function CallToolbar({ onLeave }: { onLeave: () => void }) {
  const { useMicrophoneState, useCameraState, useCallCallingState } = useCallStateHooks();
  const { microphone, isMute: micOff } = useMicrophoneState();
  const { camera, isMute: cameraOff } = useCameraState();
  const callingState = useCallCallingState();

  useEffect(() => {
    if (callingState === CallingState.LEFT) onLeave();
  }, [callingState, onLeave]);

  const button = "w-10 h-10 rounded-full flex items-center justify-center backdrop-blur-md transition-colors";
  const on = "bg-black/50 text-white hover:bg-black/70";
  const off = "bg-[#EF4444]/80 text-white hover:bg-[#EF4444]";

  return (
    <div className="absolute bottom-3 left-1/2 -translate-x-1/2 z-20 flex gap-2">
      <button
        onClick={() => microphone.toggle().catch(() => undefined)}
        aria-label={micOff ? "Turn microphone on" : "Turn microphone off"}
        className={cn(button, micOff ? off : on)}
      >
        {micOff ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
      </button>
      <button
        onClick={() => camera.toggle().catch(() => undefined)}
        aria-label={cameraOff ? "Turn camera on" : "Turn camera off"}
        className={cn(button, cameraOff ? off : on)}
      >
        {cameraOff ? <CameraOff className="w-4 h-4" /> : <Camera className="w-4 h-4" />}
      </button>
    </div>
  );
}

/** What the coach is actually receiving, as reported by the backend. */
function PipelineBadges({ system }: { system: SystemStatus }) {
  if (!system.health) return null;
  const items = [
    { label: system.health.video ? "Sees you" : "No video", ok: system.health.video },
    { label: system.health.audio ? "Hears you" : "No audio", ok: system.health.audio },
    { label: system.health.model ? "Coach connected" : "Coach disconnected", ok: system.health.model },
  ];
  return (
    <div className="absolute top-3 left-3 z-20 flex flex-wrap gap-2">
      {items.map(({ label, ok }) => (
        <span
          key={label}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-black/60 backdrop-blur-md text-white/90"
        >
          <span className={cn("w-1.5 h-1.5 rounded-full", ok ? "bg-[#22C55E]" : "bg-[#F59E0B]")} />
          {label}
        </span>
      ))}
    </div>
  );
}
