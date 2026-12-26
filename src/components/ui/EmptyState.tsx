import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import GlassCard from "./GlassCard";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  children: React.ReactNode;
}

export default function EmptyState({ icon: Icon, title, children }: EmptyStateProps) {
  return (
    <GlassCard className="p-12 text-center" hover={false}>
      <Icon className="w-8 h-8 text-white/30 mx-auto mb-4" />
      <h3 className="text-sm font-medium text-white/70 mb-1">{title}</h3>
      <p className="text-xs text-white/50">{children}</p>
      <Link
        href="/practice"
        className="inline-block mt-5 px-4 py-2 text-xs font-medium rounded-lg bg-[#4F8CFF]/15 text-[#4F8CFF] border border-[#4F8CFF]/20 hover:bg-[#4F8CFF]/25 transition-colors"
      >
        Choose a scenario
      </Link>
    </GlassCard>
  );
}
