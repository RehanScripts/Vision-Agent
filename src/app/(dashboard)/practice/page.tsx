"use client";

import Link from "next/link";
import { Clock, Radio } from "lucide-react";
import GlassCard from "@/components/ui/GlassCard";
import { SCENARIOS } from "@/lib/scenarios";

export default function PracticePage() {
  return (
    <div className="space-y-6">
      <p className="text-sm text-white/60 max-w-2xl">
        Pick a scenario. The coach takes on the matching role: interviewer, investor, committee chair or audience.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {SCENARIOS.map(({ name, description, icon: Icon, color, duration }) => (
          <Link key={name} href={`/dashboard?scenario=${encodeURIComponent(name)}`} className="block">
            <GlassCard className="p-5 h-full flex flex-col">
              <span
                className="w-11 h-11 rounded-xl flex items-center justify-center"
                style={{ backgroundColor: `${color}1A`, color }}
              >
                <Icon className="w-5 h-5" />
              </span>
              <h2 className="text-base font-semibold text-white/90 mt-4">{name}</h2>
              <p className="text-sm text-white/60 mt-1 flex-1">{description}</p>
              <p className="flex items-center gap-1.5 text-xs text-white/50 mt-4">
                <Clock className="w-3.5 h-3.5" /> {duration}
              </p>
            </GlassCard>
          </Link>
        ))}
        <Link href="/dashboard?demo=1" className="block">
          <GlassCard className="p-5 h-full flex flex-col border-dashed">
            <span className="w-11 h-11 rounded-xl flex items-center justify-center bg-white/[0.06] text-white/70">
              <Radio className="w-5 h-5" />
            </span>
            <h2 className="text-base font-semibold text-white/90 mt-4">Watch the demo</h2>
            <p className="text-sm text-white/60 mt-1 flex-1">
              A scripted session with simulated numbers. No camera, microphone or API keys.
            </p>
            <p className="flex items-center gap-1.5 text-xs text-white/50 mt-4">
              <Clock className="w-3.5 h-3.5" /> About a minute
            </p>
          </GlassCard>
        </Link>
      </div>
    </div>
  );
}
