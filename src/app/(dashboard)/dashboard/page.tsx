"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Eye, Gauge, MessageCircleWarning, PersonStanding, Play, Radio, Square } from "lucide-react";
import ChatPanel from "@/components/dashboard/ChatPanel";
import FeedbackPanel from "@/components/dashboard/FeedbackPanel";
import StreamCallPanel from "@/components/dashboard/StreamCallPanel";
import VideoUploadPanel from "@/components/dashboard/VideoUploadPanel";
import GlassCard from "@/components/ui/GlassCard";
import MetricCard, { type Verdict } from "@/components/ui/MetricCard";
import ProgressBar from "@/components/ui/ProgressBar";
import { useBackendHealth } from "@/hooks/useBackendHealth";
import { useMetricsStream } from "@/hooks/useMetricsStream";
import { GOOD_PACE, PACE_COLOR, show } from "@/lib/metrics";
import { DEFAULT_SCENARIO, findScenario } from "@/lib/scenarios";
import { SessionRecorder } from "@/lib/sessionRecorder";
import { addSession, useSettings } from "@/lib/sessionStore";
import type { SpeakingMetrics, SystemStatus } from "@/lib/types";

export default function DashboardPageWrapper() {
  // useSearchParams needs a Suspense boundary for the static build
  return (
    <Suspense fallback={<p className="text-sm text-white/50 text-center py-24">Loading…</p>}>
      <DashboardPage />
    </Suspense>
  );
}

const button =
  "inline-flex items-center gap-2 px-4 py-2 text-xs font-medium rounded-lg border transition-colors disabled:opacity-40 disabled:cursor-not-allowed";

function DashboardPage() {
  const params = useSearchParams();
  const settings = useSettings();
  const scenario = findScenario(params.get("scenario")) ?? findScenario(settings.scenario) ?? DEFAULT_SCENARIO;

  const { liveAvailable } = useBackendHealth();
  const stream = useMetricsStream();
  const { connection, session, metrics, startDemo, stopSession } = stream;
  const [callId, setCallId] = useState<string | null>(null);

  const running = session === "active" || session === "demo";
  const connected = connection === "connected";

  // ── Recording: starts with the session, saves however it ends ──────────
  const recorderRef = useRef<SessionRecorder | null>(null);
  useEffect(() => {
    if (!running) return;
    const recorder = new SessionRecorder();
    recorderRef.current = recorder;
    // Runs on stop, on a lost connection, and on leaving the page.
    return () => {
      recorderRef.current = null;
      const result = recorder.finish();
      if (!result) return;
      addSession({
        ...result,
        title: session === "demo" ? "Demo session" : scenario.name,
        scenario: session === "demo" ? null : scenario.name,
        source: session === "demo" ? "demo" : "live",
      });
    };
  }, [running, session, scenario.name]);

  useEffect(() => {
    if (metrics) recorderRef.current?.add(metrics);
  }, [metrics]);

  // ── /dashboard?demo=1 starts the demo once ─────────────────────────────
  const wantsDemo = params.get("demo") === "1";
  const demoStarted = useRef(false);
  useEffect(() => {
    if (wantsDemo && connected && !demoStarted.current) {
      demoStarted.current = true;
      startDemo();
    }
  }, [wantsDemo, connected, startDemo]);

  // The coach has nobody to coach once the user leaves the call.
  const handleCallChange = useCallback(
    (id: string | null) => {
      setCallId(id);
      if (id === null && (session === "active" || session === "starting")) stopSession();
    },
    [session, stopSession],
  );

  return (
    <div className="space-y-6">
      {/* ── Controls ── */}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-72">
          <div className="flex items-center gap-2">
            <scenario.icon className="w-4 h-4" style={{ color: scenario.color }} />
            <h2 className="text-base font-semibold text-white/90">{scenario.name}</h2>
            {running && (
              <span className="flex items-center gap-1.5 text-xs text-white/60">
                <span className="w-2 h-2 rounded-full bg-[#EF4444] animate-pulse" />
                {session === "demo" ? "Demo, simulated data" : "Live"}
              </span>
            )}
          </div>
          <p className="text-sm text-white/55 mt-1">{scenario.prompt}</p>
        </div>
        <div className="flex items-center gap-2">
          {session === "idle" ? (
            <>
              <button
                onClick={() =>
                  callId &&
                  stream.startSession({
                    callId,
                    scenario: scenario.name,
                    interruptions: settings.interruptions,
                  })
                }
                disabled={!connected || !callId}
                title={callId ? undefined : "Join the call first"}
                className={`${button} bg-[#4F8CFF]/15 text-[#4F8CFF] border-[#4F8CFF]/20 hover:bg-[#4F8CFF]/25`}
              >
                <Play className="w-3.5 h-3.5" /> Start session
              </button>
              <button
                onClick={startDemo}
                disabled={!connected}
                className={`${button} bg-[#8B5CF6]/15 text-[#A78BFA] border-[#8B5CF6]/20 hover:bg-[#8B5CF6]/25`}
              >
                <Radio className="w-3.5 h-3.5" /> Try the demo
              </button>
            </>
          ) : (
            <button
              onClick={stopSession}
              className={`${button} bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/20 hover:bg-[#EF4444]/25`}
            >
              <Square className="w-3.5 h-3.5" />
              {session === "starting" ? "Coach is joining… Cancel" : "Stop session"}
            </button>
          )}
        </div>
      </div>

      <div role="status" className="empty:hidden space-y-1">
        {connection !== "connected" && (
          <p className="text-sm text-[#F59E0B]">
            {connection === "connecting"
              ? "Connecting to the server…"
              : "Can't reach the server. Start the Python backend; this page reconnects by itself."}
          </p>
        )}
        {stream.notice && <p className="text-sm text-[#F59E0B]">{stream.notice}</p>}
        {session === "active" && <LiveHints system={stream.system} metrics={metrics} />}
      </div>

      {/* ── Video and metrics ── */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-3">
          <StreamCallPanel
            available={liveAvailable}
            demo={session === "demo"}
            cameraOnJoin={settings.cameraOnJoin}
            sessionActive={session === "active"}
            system={stream.system}
            onCallChange={handleCallChange}
          />
        </div>
        <div className="lg:col-span-2 grid grid-cols-2 gap-4">
          <LiveMetrics metrics={metrics} />
        </div>
      </div>

      {/* ── Conversation and feedback ── */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-3">
          <ChatPanel
            messages={stream.chat}
            transcript={stream.transcript}
            conversation={stream.conversation}
            active={running}
            onSend={stream.sendMessage}
          />
        </div>
        <div className="lg:col-span-2">
          <FeedbackPanel feedback={stream.feedback} active={running} />
        </div>
      </div>

      <VideoUploadPanel />
    </div>
  );
}

/** Says why something isn't being measured, instead of just showing dashes. */
function LiveHints({ system, metrics }: { system: SystemStatus | null; metrics: SpeakingMetrics | null }) {
  const hints: string[] = [];
  if (system?.health && !system.health.model) {
    hints.push("The coach lost its connection to Gemini. Stop and start the session again.");
  }
  if (system?.session_mode === "audio_only") {
    hints.push("The coach can't see you. Turn your camera on for eye contact and posture.");
  }
  if (system?.session_mode === "video_only") {
    hints.push("The coach can't hear you. Turn your microphone on for pace and filler words.");
  }
  if (metrics && metrics.source === "mediapipe" && metrics.face_detected && !metrics.pose_detected) {
    hints.push("Your shoulders are out of frame, so posture isn't scored. Move back a little.");
  }
  return hints.map((hint) => (
    <p key={hint} className="text-sm text-white/60">
      {hint}
    </p>
  ));
}

function LiveMetrics({ metrics }: { metrics: SpeakingMetrics | null }) {
  const face = metrics?.face_detected ? metrics : null;
  const pose = metrics?.pose_detected ? metrics : null;
  const wpm = metrics?.words_per_minute || null;
  const [slow, fast] = GOOD_PACE;

  const pace: Verdict | null =
    wpm === null
      ? null
      : wpm > fast
        ? { good: false, text: "Slow down" }
        : wpm < slow
          ? { good: false, text: "Speed up" }
          : { good: true, text: "Good pace" };

  return (
    <>
      <MetricCard
        label="Pace"
        value={wpm}
        unit="wpm"
        verdict={pace}
        icon={<Gauge className="w-5 h-5" />}
        color={PACE_COLOR}
      >
        <ProgressBar value={((wpm ?? 0) / 220) * 100} color={PACE_COLOR} />
      </MetricCard>
      <MetricCard
        label="Filler words"
        value={metrics ? metrics.filler_words : null}
        icon={<MessageCircleWarning className="w-5 h-5" />}
        color="#F59E0B"
      >
        <p className="text-xs text-white/50">Um, uh, you know, basically…</p>
      </MetricCard>
      <MetricCard
        label="Eye contact"
        value={face?.eye_contact ?? null}
        unit="%"
        verdict={face && (face.eye_contact >= 70 ? { good: true, text: "Strong" } : { good: false, text: "Look up" })}
        icon={<Eye className="w-5 h-5" />}
        color="#22C55E"
      >
        <ProgressBar value={face?.eye_contact ?? 0} color="#22C55E" />
      </MetricCard>
      <MetricCard
        label="Posture"
        value={pose?.posture_score ?? null}
        unit="%"
        verdict={pose && (pose.posture_score >= 75 ? { good: true, text: "Upright" } : { good: false, text: "Adjust" })}
        icon={<PersonStanding className="w-5 h-5" />}
        color="#A78BFA"
      >
        <ProgressBar value={pose?.posture_score ?? 0} color="#8B5CF6" />
      </MetricCard>
      <GlassCard className="col-span-2 p-4 sm:p-5 grid grid-cols-3 gap-4" hover={false}>
        {[
          { label: "Head stability", value: face?.head_stability },
          { label: "Engagement", value: face?.facial_engagement },
          { label: "Attention", value: face?.attention_intensity },
        ].map(({ label, value }) => (
          <div key={label}>
            <p className="text-xs text-white/55">{label}</p>
            <p className="text-xl font-semibold text-white/90 mt-1 tabular-nums">{show(value, "%")}</p>
          </div>
        ))}
      </GlassCard>
    </>
  );
}
