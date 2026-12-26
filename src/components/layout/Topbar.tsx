"use client";

import { usePathname } from "next/navigation";
import { useBackendHealth, type BackendHealth } from "@/hooks/useBackendHealth";

const pageTitles: Record<string, string> = {
  "/dashboard": "Live Session",
  "/analytics": "Analytics",
  "/history": "Session History",
  "/practice": "Practice",
  "/settings": "Settings",
};

function describe({ online, liveAvailable, missingKeys }: BackendHealth) {
  if (online === null) return { color: "#94A3B8", text: "Checking server…", hint: "" };
  if (!online) {
    return { color: "#EF4444", text: "Server offline", hint: "Start the Python backend. See the README." };
  }
  if (!liveAvailable) {
    return {
      color: "#F59E0B",
      text: "Demo and uploads ready",
      hint: `For live coaching, add ${missingKeys.join(", ")} to .env`,
    };
  }
  return { color: "#22C55E", text: "Live coaching ready", hint: "" };
}

export default function Topbar() {
  const pathname = usePathname();
  const { color, text, hint } = describe(useBackendHealth());

  return (
    <header className="sticky top-0 z-40 h-16 flex items-center justify-between px-4 md:px-6 bg-[#0B0F19]/70 backdrop-blur-2xl border-b border-white/[0.06]">
      <h1 className="text-lg font-semibold text-white">{pageTitles[pathname] ?? "SpeakAI"}</h1>
      <div className="flex items-center gap-2 text-xs text-white/60" title={hint} role="status">
        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
        {text}
      </div>
    </header>
  );
}
