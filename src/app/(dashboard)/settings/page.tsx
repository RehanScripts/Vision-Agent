"use client";

import { motion } from "framer-motion";
import GlassCard from "@/components/ui/GlassCard";
import { SCENARIOS } from "@/lib/scenarios";
import { saveSettings, useSettings, type UserSettings } from "@/lib/sessionStore";
import { cn } from "@/lib/utils";

function Toggle({ label, enabled, onChange }: { label: string; enabled: boolean; onChange: () => void }) {
  return (
    <button
      role="switch"
      aria-checked={enabled}
      aria-label={label}
      onClick={onChange}
      className={cn(
        "relative w-11 h-6 rounded-full transition-colors flex-shrink-0",
        enabled ? "bg-[#4F8CFF]" : "bg-white/15",
      )}
    >
      <motion.span
        className="absolute top-0.5 w-5 h-5 rounded-full bg-white"
        initial={false}
        animate={{ left: enabled ? 22 : 2 }}
        transition={{ type: "spring", stiffness: 500, damping: 30 }}
      />
    </button>
  );
}

function Row({ title, hint, children }: { title: string; hint: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-6 py-5 first:pt-0 last:pb-0">
      <div>
        <p className="text-sm font-medium text-white/90">{title}</p>
        <p className="text-xs text-white/55 mt-1">{hint}</p>
      </div>
      {children}
    </div>
  );
}

export default function SettingsPage() {
  const settings = useSettings();
  const update = (change: Partial<UserSettings>) => saveSettings({ ...settings, ...change });

  return (
    <div className="max-w-2xl space-y-4">
      <GlassCard className="p-6 divide-y divide-white/[0.06]" hover={false}>
        <Row title="Turn the camera on when joining" hint="With it off, you're coached on speech only. You can switch it on during the call.">
          <Toggle
            label="Turn the camera on when joining"
            enabled={settings.cameraOnJoin}
            onChange={() => update({ cameraOnJoin: !settings.cameraOnJoin })}
          />
        </Row>
        <Row title="Let the coach speak up" hint="With it off, the coach waits until you ask or clearly finish.">
          <Toggle
            label="Let the coach speak up"
            enabled={settings.interruptions}
            onChange={() => update({ interruptions: !settings.interruptions })}
          />
        </Row>
        <Row title="Default scenario" hint="Used when you open the dashboard directly.">
          <select
            aria-label="Default scenario"
            value={settings.scenario}
            onChange={(e) => update({ scenario: e.target.value })}
            className="bg-[#141824] border border-white/10 rounded-lg px-3 py-2 text-sm text-white/90 focus:outline-none focus:ring-2 focus:ring-[#4F8CFF]/40"
          >
            {SCENARIOS.map((s) => (
              <option key={s.name}>{s.name}</option>
            ))}
          </select>
        </Row>
      </GlassCard>
      <p className="text-xs text-white/50">
        Changes are saved as you make them, in this browser only. They apply to the next session.
      </p>
    </div>
  );
}
