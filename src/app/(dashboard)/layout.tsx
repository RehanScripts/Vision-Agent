"use client";

import { useState } from "react";
import GradientBlobs from "@/components/background/GradientBlobs";
import Sidebar from "@/components/layout/Sidebar";
import Topbar from "@/components/layout/Topbar";
import { cn } from "@/lib/utils";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="relative min-h-screen">
      <GradientBlobs />
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} />
      <div
        className={cn(
          "pb-16 md:pb-0 md:pl-[72px] transition-[padding] duration-300",
          !collapsed && "lg:pl-[240px]",
        )}
      >
        <Topbar />
        <main className="p-4 md:p-6 max-w-[1500px] mx-auto">{children}</main>
      </div>
    </div>
  );
}
