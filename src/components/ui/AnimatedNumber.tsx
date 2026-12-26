"use client";

import { useEffect } from "react";
import { motion, useSpring, useTransform } from "framer-motion";

interface AnimatedNumberProps {
  value: number;
  /** Seconds. Live values need a short one to keep up. */
  duration?: number;
  className?: string;
}

export default function AnimatedNumber({ value, duration = 1, className }: AnimatedNumberProps) {
  const spring = useSpring(0, { duration: duration * 1000, bounce: 0 });
  const text = useTransform(spring, (v) => String(Math.round(v)));

  useEffect(() => {
    spring.set(value);
  }, [spring, value]);

  return <motion.span className={className}>{text}</motion.span>;
}
