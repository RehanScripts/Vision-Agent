"use client";

import { ArrowUpRight, BarChart3, CheckCircle2, TrendingDown, TrendingUp } from "lucide-react";
import ScoreChart from "@/components/analytics/ScoreChart";
import AnimatedNumber from "@/components/ui/AnimatedNumber";
import Badge from "@/components/ui/Badge";
import EmptyState from "@/components/ui/EmptyState";
import GlassCard from "@/components/ui/GlassCard";
import { computeAnalytics, insights } from "@/lib/analytics";
import { show } from "@/lib/metrics";
import { useSessions } from "@/lib/sessionStore";

export default function AnalyticsPage() {
  const sessions = useSessions();
  if (sessions === null) return null; // hydrating
  if (sessions.length === 0) {
    return (
      <EmptyState icon={BarChart3} title="Nothing to analyse yet">
        Finish a practice session or analyse a recording to see how you&apos;re doing.
      </EmptyState>
    );
  }

  const a = computeAnalytics(sessions);
  const tiles = [
    { label: "Pace", value: show(a.wpm), unit: "words per minute" },
    { label: "Filler words", value: a.fillersPerMinute?.toFixed(1) ?? "–", unit: "per minute" },
    { label: "Eye contact", value: show(a.eyeContact, "%"), unit: "average" },
    { label: "Posture", value: show(a.posture, "%"), unit: "average" },
  ];

  return (
    <div className="space-y-6">
      {a.demoOnly && (
        <p className="text-sm text-[#F59E0B]">
          These are simulated numbers from the demo. They disappear from this page after your first real session.
        </p>
      )}

      <GlassCard className="p-6 md:p-8 flex flex-col md:flex-row md:items-center gap-8" hover={false} glow="blue">
        <div className="md:pr-8 md:border-r border-white/[0.08]">
          <p className="text-sm text-white/60">Average score</p>
          <p className="mt-1">
            {a.score === null ? (
              <span className="text-6xl font-bold text-white/30">–</span>
            ) : (
              <AnimatedNumber value={a.score} className="text-6xl font-bold text-white" />
            )}
            <span className="text-xl text-white/40 ml-1">/ 100</span>
          </p>
          <p className="text-xs text-white/50 mt-2">
            {a.sessionCount} {a.sessionCount === 1 ? "session" : "sessions"},{" "}
            {a.totalMinutes < 1 ? "under a minute" : `${Math.round(a.totalMinutes)} min`} in total
          </p>
          {a.scoreChange !== null && a.scoreChange !== 0 && (
            <Badge variant={a.scoreChange > 0 ? "green" : "warning"} className="mt-3">
              {a.scoreChange > 0 ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
              {a.scoreChange > 0 ? "Up" : "Down"} {Math.abs(a.scoreChange)} on your previous five
            </Badge>
          )}
        </div>
        <dl className="flex-1 grid grid-cols-2 lg:grid-cols-4 gap-6">
          {tiles.map(({ label, value, unit }) => (
            <div key={label}>
              <dt className="text-sm text-white/60">{label}</dt>
              <dd className="text-3xl font-semibold text-white/90 mt-1">{value}</dd>
              <dd className="text-xs text-white/50">{unit}</dd>
            </div>
          ))}
        </dl>
      </GlassCard>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <GlassCard className="p-6 lg:col-span-3" hover={false}>
          <h2 className="text-base font-semibold text-white/90 mb-4">Session by session</h2>
          <ScoreChart
            points={a.trend.map((s, i) => ({ ...s.metrics, label: `#${a.sessionCount - a.trend.length + i + 1}` }))}
          />
        </GlassCard>
        <GlassCard className="p-6 lg:col-span-2" hover={false}>
          <h2 className="text-base font-semibold text-white/90 mb-4">What to work on</h2>
          <ul className="space-y-4">
            {insights(a).map(({ kind, text }) => (
              <li key={text} className="flex gap-3 text-sm text-white/75 leading-relaxed">
                {kind === "strength" ? (
                  <CheckCircle2 className="w-4 h-4 mt-0.5 text-[#22C55E] flex-shrink-0" aria-label="Strength" />
                ) : (
                  <ArrowUpRight className="w-4 h-4 mt-0.5 text-[#F59E0B] flex-shrink-0" aria-label="To improve" />
                )}
                {text}
              </li>
            ))}
          </ul>
        </GlassCard>
      </div>
    </div>
  );
}
