"use client";

import { MotionConfig } from "framer-motion";

/** Respects the operating system's "reduce motion" setting everywhere. */
export default function MotionProvider({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
