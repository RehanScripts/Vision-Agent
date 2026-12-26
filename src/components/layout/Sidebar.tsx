"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
import {
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Github,
  History,
  LayoutDashboard,
  Mic,
  Settings,
  Sparkles,
} from "lucide-react";
import { REPO_URL } from "@/lib/config";
import { cn } from "@/lib/utils";

const navItems = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Practice", href: "/practice", icon: Mic },
  { label: "Analytics", href: "/analytics", icon: BarChart3 },
  { label: "History", href: "/history", icon: History },
  { label: "Settings", href: "/settings", icon: Settings },
];

/** Bottom bar on phones, icon rail on tablets, full sidebar on desktops. */
export default function Sidebar({
  collapsed,
  onToggle,
}: {
  collapsed: boolean;
  onToggle: () => void;
}) {
  const pathname = usePathname();
  const label = cn("hidden whitespace-nowrap", !collapsed && "lg:inline");

  return (
    <aside
      className={cn(
        "fixed z-50 flex bg-[#0B0F19]/90 backdrop-blur-2xl border-white/[0.06] transition-[width] duration-300",
        "inset-x-0 bottom-0 h-16 border-t",
        "md:inset-x-auto md:left-0 md:top-0 md:h-auto md:w-[72px] md:flex-col md:border-t-0 md:border-r",
        !collapsed && "lg:w-[240px]",
      )}
    >
      <Link href="/" className="hidden md:flex items-center gap-3 h-16 px-[18px]" aria-label="SpeakAI home">
        <span className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#4F8CFF] to-[#8B5CF6] flex items-center justify-center flex-shrink-0">
          <Sparkles className="w-5 h-5 text-white" />
        </span>
        <span className={cn(label, "text-lg font-bold text-white/90")}>SpeakAI</span>
      </Link>

      <nav className="flex flex-1 justify-around items-center md:flex-col md:justify-start md:items-stretch md:gap-1 md:p-3">
        {navItems.map(({ label: text, href, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              aria-label={text}
              aria-current={active ? "page" : undefined}
              title={text}
              className={cn(
                "relative flex items-center gap-3 px-3.5 py-2.5 rounded-xl transition-colors",
                active ? "text-white" : "text-white/50 hover:text-white/80",
              )}
            >
              {active && (
                <motion.span
                  layoutId="nav-active"
                  className="absolute inset-0 rounded-xl bg-white/[0.06] border border-white/[0.08]"
                  transition={{ type: "spring", stiffness: 350, damping: 30 }}
                />
              )}
              <Icon className={cn("w-5 h-5 flex-shrink-0 relative", active && "text-[#4F8CFF]")} />
              <span className={cn(label, "text-sm font-medium relative")}>{text}</span>
            </Link>
          );
        })}
      </nav>

      <div className="hidden md:flex flex-col gap-1 p-3 border-t border-white/[0.06]">
        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          title="Source on GitHub"
          aria-label="Source on GitHub"
          className="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-white/50 hover:text-white/80 transition-colors"
        >
          <Github className="w-5 h-5 flex-shrink-0" />
          <span className={cn(label, "text-sm font-medium")}>Source on GitHub</span>
        </a>
        <button
          onClick={onToggle}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="hidden lg:flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-white/40 hover:text-white/70 transition-colors"
        >
          {collapsed ? <ChevronRight className="w-5 h-5" /> : <ChevronLeft className="w-5 h-5" />}
          <span className={cn(label, "text-sm")}>Collapse</span>
        </button>
      </div>
    </aside>
  );
}
