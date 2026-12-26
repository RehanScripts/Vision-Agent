"use client";

import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, Lightbulb } from "lucide-react";
import GlassCard from "@/components/ui/GlassCard";
import type { CoachingFeedback } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Rule-based tips, newest first. */
export default function FeedbackPanel({ feedback, active }: { feedback: CoachingFeedback[]; active: boolean }) {
  return (
    <GlassCard className="flex flex-col h-[380px]" hover={false}>
      <h2 className="flex items-center gap-2 px-5 py-4 text-sm font-semibold text-white/80 border-b border-white/[0.06]">
        <Lightbulb className="w-4 h-4 text-[#F59E0B]" /> Live feedback
      </h2>
      <div className="flex-1 overflow-y-auto p-4 space-y-2" aria-live="polite">
        {feedback.length === 0 && (
          <p className="text-xs text-white/50 text-center pt-16">
            {active ? "Watching. Tips appear here when something is worth changing." : "Tips appear here during a session."}
          </p>
        )}
        <AnimatePresence initial={false}>
          {feedback.map((card) => {
            const warning = card.severity === "warning";
            const Icon = warning ? AlertTriangle : Lightbulb;
            return (
              <motion.div
                key={card.id}
                layout
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn(
                  "flex gap-3 rounded-xl border p-3",
                  warning ? "bg-[#F59E0B]/[0.06] border-[#F59E0B]/20" : "bg-white/[0.03] border-white/[0.08]",
                )}
              >
                <Icon className={cn("w-4 h-4 mt-0.5 flex-shrink-0", warning ? "text-[#F59E0B]" : "text-[#4F8CFF]")} />
                <div className="min-w-0">
                  <p className="text-sm font-medium text-white/90">
                    {card.headline}{" "}
                    <span className="font-normal text-xs text-white/50">{card.explanation}</span>
                  </p>
                  <p className="text-xs text-white/60 mt-0.5">{card.tip}</p>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </GlassCard>
  );
}
