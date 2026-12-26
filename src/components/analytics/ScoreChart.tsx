"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { GOOD_PACE, PACE_COLOR, SCORES } from "@/lib/metrics";
import type { MetricAverages } from "@/lib/sessionStore";

export interface ChartPoint extends MetricAverages {
  label: string;
}

const PACE = [{ key: "words_per_minute" as const, label: "Words per minute", color: PACE_COLOR }];

/**
 * Scores and pace over time. Two plots, because a percentage and a speaking
 * rate on one axis would suggest they can be compared.
 */
export default function ScoreChart({ points, height = 240 }: { points: ChartPoint[]; height?: number }) {
  const has = (key: keyof MetricAverages) => points.some((p) => p[key] !== null);
  const scores = SCORES.filter((s) => has(s.key));
  if (points.length < 2) {
    return <p className="text-xs text-white/50 py-6 text-center">Not enough data for a chart yet.</p>;
  }
  return (
    <div className="space-y-6">
      {scores.length > 0 && (
        <Plot title="Scores, out of 100" series={scores} points={points} height={height} domain={[0, 100]} />
      )}
      {has("words_per_minute") && (
        <Plot
          title={`Words per minute (${GOOD_PACE[0]}–${GOOD_PACE[1]} is easy to follow)`}
          series={PACE}
          points={points}
          height={Math.round(height * 0.6)}
          domain={[0, 220]}
          band={GOOD_PACE}
        />
      )}
    </div>
  );
}

interface PlotProps {
  title: string;
  series: Array<{ key: keyof MetricAverages; label: string; color: string }>;
  points: ChartPoint[];
  height: number;
  domain: [number, number];
  band?: [number, number];
}

function Plot({ title, series, points, height, domain, band }: PlotProps) {
  const tick = { fill: "rgba(255,255,255,0.5)", fontSize: 11 };
  return (
    <figure>
      <figcaption className="flex flex-wrap items-center gap-x-4 gap-y-1 mb-3 text-xs text-white/60">
        <span className="mr-auto">{title}</span>
        {series.length > 1 &&
          series.map((s) => (
            <span key={s.key} className="flex items-center gap-1.5">
              <span className="w-3 h-0.5 rounded-full" style={{ backgroundColor: s.color }} />
              {s.label}
            </span>
          ))}
      </figcaption>
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 6, right: 8, left: -22, bottom: 0 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
            {band && <ReferenceArea y1={band[0]} y2={band[1]} fill={series[0].color} fillOpacity={0.08} />}
            <XAxis dataKey="label" tick={tick} tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis domain={domain} tick={tick} tickLine={false} axisLine={false} tickCount={5} />
            <Tooltip
              cursor={{ stroke: "rgba(255,255,255,0.25)" }}
              contentStyle={{
                background: "#141824",
                border: "1px solid rgba(255,255,255,0.1)",
                borderRadius: 12,
                fontSize: 12,
              }}
              labelStyle={{ color: "rgba(255,255,255,0.6)" }}
              itemStyle={{ color: "#fff" }}
              formatter={(value) => Math.round(Number(value))}
            />
            {series.map((s) => (
              <Line
                key={s.key}
                dataKey={s.key}
                name={s.label}
                stroke={s.color}
                strokeWidth={2}
                dot={points.length <= 12 ? { r: 4, fill: s.color, stroke: "#121620", strokeWidth: 2 } : false}
                activeDot={{ r: 5, stroke: "#121620", strokeWidth: 2 }}
                isAnimationActive={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
