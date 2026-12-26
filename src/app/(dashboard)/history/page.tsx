"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, FileVideo, History, Radio, Trash2, Video } from "lucide-react";
import ScoreChart from "@/components/analytics/ScoreChart";
import { ScoreRow } from "@/components/dashboard/VideoUploadPanel";
import Badge from "@/components/ui/Badge";
import EmptyState from "@/components/ui/EmptyState";
import GlassCard from "@/components/ui/GlassCard";
import { formatDuration, show } from "@/lib/metrics";
import { findScenario, type BadgeColor } from "@/lib/scenarios";
import { clearSessions, deleteSession, useSessions, type StoredSession } from "@/lib/sessionStore";
import { cn } from "@/lib/utils";

const icons = { live: Video, demo: Radio, upload: FileVideo };

function badgeFor(s: StoredSession): { text: string; color: BadgeColor } {
  if (s.source === "demo") return { text: "Simulated", color: "neutral" };
  if (s.source === "upload") return { text: "Recording", color: "violet" };
  return { text: "Live", color: findScenario(s.scenario)?.badge ?? "blue" };
}

export default function HistoryPage() {
  const sessions = useSessions();
  const [openId, setOpenId] = useState<string | null>(null);

  if (sessions === null) return null; // hydrating
  if (sessions.length === 0) {
    return (
      <EmptyState icon={History} title="No sessions yet">
        Finish a practice session or analyse a recording, and it appears here.
      </EmptyState>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-sm text-white/55">
        <p>
          {sessions.length} {sessions.length === 1 ? "session" : "sessions"}, stored only in this browser
        </p>
        <button
          onClick={() => window.confirm("Delete all sessions? This can't be undone.") && clearSessions()}
          className="flex items-center gap-1.5 text-xs text-[#F87171]/80 hover:text-[#F87171] transition-colors"
        >
          <Trash2 className="w-3.5 h-3.5" /> Delete all
        </button>
      </div>

      {sessions.map((s) => {
        const Icon = icons[s.source];
        const badge = badgeFor(s);
        const open = openId === s.id;
        return (
          <GlassCard key={s.id} hover={false}>
            <button
              onClick={() => setOpenId(open ? null : s.id)}
              aria-expanded={open}
              className="w-full flex items-center gap-4 p-4 md:p-5 text-left"
            >
              <span className="hidden sm:flex w-10 h-10 rounded-xl bg-white/[0.05] items-center justify-center flex-shrink-0">
                <Icon className="w-4 h-4 text-white/60" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-2">
                  <span className="text-sm font-medium text-white/90 truncate">{s.title}</span>
                  <Badge variant={badge.color}>{badge.text}</Badge>
                </span>
                <span className="block text-xs text-white/50 mt-1">
                  {new Date(s.date).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })},{" "}
                  {formatDuration(s.durationSeconds)} long
                </span>
              </span>
              <span className="text-right">
                <span className="block text-xl font-bold text-white/90">{show(s.score)}</span>
                <span className="block text-xs text-white/50">out of 100</span>
              </span>
              <ChevronDown className={cn("w-4 h-4 text-white/40 transition-transform", open && "rotate-180")} />
            </button>
            <AnimatePresence initial={false}>
              {open && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <div className="p-4 md:p-5 pt-0 md:pt-0 space-y-5">
                    <ScoreRow score={s.score} metrics={s.metrics} />
                    {s.fillerWords !== null && (
                      <p className="text-sm text-white/70">
                        {s.metrics.words_per_minute !== null &&
                          `${Math.round(s.metrics.words_per_minute)} words per minute on average. `}
                        {s.fillerWords} filler {s.fillerWords === 1 ? "word" : "words"} in total.
                      </p>
                    )}
                    <ScoreChart
                      points={s.timeline.map((p) => ({ ...p, label: formatDuration(p.time) }))}
                      height={200}
                    />
                    <button
                      onClick={() => deleteSession(s.id)}
                      className="flex items-center gap-1.5 text-xs text-white/50 hover:text-[#F87171] transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Delete this session
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </GlassCard>
        );
      })}
    </div>
  );
}
