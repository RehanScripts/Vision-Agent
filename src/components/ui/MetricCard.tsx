"use client";

import GlassCard from "./GlassCard";
import AnimatedNumber from "./AnimatedNumber";
import { cn } from "@/lib/utils";

export interface Verdict {
  good: boolean;
  text: string;
}

interface MetricCardProps {
  label: string;
  /** null when there is nothing to measure. */
  value: number | null;
  unit?: string;
  verdict?: Verdict | null;
  icon: React.ReactNode;
  color: string;
  children?: React.ReactNode;
}

export default function MetricCard({
  label,
  value,
  unit,
  verdict,
  icon,
  color,
  children,
}: MetricCardProps) {
  return (
    <GlassCard className="p-4 sm:p-5 h-full" hover={false}>
      <div className="flex items-center gap-3">
        <div
          className="flex items-center justify-center w-9 h-9 rounded-xl flex-shrink-0"
          style={{ backgroundColor: `${color}1A`, color }}
        >
          {icon}
        </div>
        <p className="text-sm text-white/60">{label}</p>
      </div>
      <div className="flex items-baseline gap-1 mt-3" style={{ color }}>
        {value === null ? (
          <span className="text-3xl font-bold text-white/25">–</span>
        ) : (
          <AnimatedNumber value={value} duration={0.5} className="text-3xl font-bold tracking-tight" />
        )}
        {unit && <span className="text-sm text-white/40 font-medium">{unit}</span>}
        {value !== null && verdict && (
          <span
            className={cn(
              "ml-auto text-xs font-medium px-2 py-1 rounded-lg whitespace-nowrap self-center",
              verdict.good ? "text-[#22C55E] bg-[#22C55E]/10" : "text-[#F59E0B] bg-[#F59E0B]/10",
            )}
          >
            {verdict.text}
          </span>
        )}
      </div>
      {children && <div className="mt-3">{children}</div>}
    </GlassCard>
  );
}
