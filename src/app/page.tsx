"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import {
  Sparkles,
  ArrowRight,
  Mic,
  Eye,
  BarChart3,
  Zap,
  PersonStanding,
  Users,
  Github,
} from "lucide-react";
import GradientBlobs from "@/components/background/GradientBlobs";
import { REPO_URL } from "@/lib/config";

const features = [
  {
    icon: Mic,
    title: "A coach that talks back",
    description:
      "An AI agent joins your video call, listens and answers out loud through Gemini Live.",
  },
  {
    icon: Eye,
    title: "Eye contact and engagement",
    description:
      "MediaPipe reads gaze, head movement and expression from your camera, several times a second.",
  },
  {
    icon: PersonStanding,
    title: "Posture",
    description:
      "Shoulder level, head position and slouching, scored the same at any camera resolution.",
  },
  {
    icon: Zap,
    title: "Pace and filler words",
    description:
      "Words per minute without counting your pauses, plus every um, uh and you know.",
  },
  {
    icon: Users,
    title: "Five scenarios",
    description:
      "Face an interviewer, an investor, a committee chair or an attentive audience.",
  },
  {
    icon: BarChart3,
    title: "Progress over time",
    description:
      "Every session and uploaded recording is charted, so you can see what is improving.",
  },
];

const container = {
  hidden: {},
  show: {
    transition: { staggerChildren: 0.08 },
  },
};

const item = {
  hidden: { opacity: 0, y: 20 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: [0.25, 0.1, 0.25, 1] as const },
  },
};

export default function LandingPage() {
  return (
    <div className="relative min-h-screen overflow-hidden">
      <GradientBlobs />

      {/* Nav */}
      <motion.nav
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between h-16 px-6 md:px-12 bg-[#0B0F19]/60 backdrop-blur-2xl border-b border-white/[0.06]"
      >
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#4F8CFF] to-[#8B5CF6] flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="text-lg font-bold bg-gradient-to-r from-white to-white/60 bg-clip-text text-transparent">
            SpeakAI
          </span>
        </div>
        <div className="flex items-center gap-4">
          <a
            href={REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-2 px-2 sm:px-4 py-2 text-sm font-medium text-white/70 hover:text-white transition-colors"
          >
            <Github className="w-4 h-4" /> GitHub
          </a>
          <Link
            href="/dashboard"
            className="px-5 py-2 text-sm font-semibold rounded-xl bg-gradient-to-r from-[#4F8CFF] to-[#8B5CF6] text-white hover:opacity-90 transition-opacity shadow-lg shadow-[#4F8CFF]/20"
          >
            Open app
          </Link>
        </div>
      </motion.nav>

      {/* Hero */}
      <section className="relative flex flex-col items-center justify-center min-h-screen px-6 pt-24 text-center">
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.1 }}
          className="max-w-4xl mx-auto"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-1.5 mb-8 text-xs font-semibold rounded-full bg-white/[0.05] border border-white/[0.08] text-white/60"
          >
            <Zap className="w-3.5 h-3.5 text-[#F59E0B]" />
            AI-Powered Public Speaking Coach
          </motion.div>

          <h1 className="text-5xl md:text-7xl font-bold leading-[1.1] tracking-tight">
            <span className="bg-gradient-to-b from-white to-white/50 bg-clip-text text-transparent">
              Speak with
            </span>
            <br />
            <span className="bg-gradient-to-r from-[#4F8CFF] to-[#8B5CF6] bg-clip-text text-transparent">
              Confidence
            </span>
          </h1>

          <p className="mt-6 text-lg md:text-xl text-white/60 max-w-2xl mx-auto leading-relaxed">
            Practise with an AI coach that joins your video call, listens, watches
            and tells you what to change while you can still change it.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mt-10">
            <Link
              href="/practice"
              className="flex items-center gap-2 px-8 py-3.5 text-sm font-semibold rounded-2xl bg-gradient-to-r from-[#4F8CFF] to-[#8B5CF6] text-white shadow-2xl shadow-[#4F8CFF]/20 hover:shadow-[#4F8CFF]/30 transition-shadow"
            >
                Start practising
                <ArrowRight className="w-4 h-4" />
              </Link>
            <Link
              href="/dashboard?demo=1"
              className="flex items-center gap-2 px-8 py-3.5 text-sm font-medium rounded-2xl bg-white/[0.05] border border-white/[0.08] text-white/60 hover:text-white hover:bg-white/[0.08] transition-all"
            >
                Watch the demo
              </Link>
          </div>
        </motion.div>

        {/* Scroll indicator */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.5 }}
          className="absolute bottom-10"
        >
          <motion.div
            animate={{ y: [0, 8, 0] }}
            transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
            className="w-5 h-8 rounded-full border border-white/[0.15] flex items-start justify-center p-1.5"
          >
            <div className="w-1 h-1.5 bg-white/30 rounded-full" />
          </motion.div>
        </motion.div>
      </section>

      {/* Features */}
      <section className="relative px-6 md:px-12 pb-32 max-w-6xl mx-auto">
        <motion.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.5 }}
          className="text-center mb-16"
        >
          <h2 className="text-3xl md:text-4xl font-bold text-white/90">
            What it does while you{" "}
            <span className="bg-gradient-to-r from-[#4F8CFF] to-[#8B5CF6] bg-clip-text text-transparent">
              speak
            </span>
          </h2>
        </motion.div>

        <motion.div
          variants={container}
          initial="hidden"
          whileInView="show"
          viewport={{ once: true }}
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
        >
          {features.map((feature) => (
            <motion.div
              key={feature.title}
              variants={item}
              className="group relative p-6 rounded-2xl border border-white/[0.06] bg-white/[0.02] hover:bg-white/[0.04] transition-colors"
            >
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#4F8CFF]/10 to-[#8B5CF6]/10 border border-white/[0.06] flex items-center justify-center mb-4">
                <feature.icon className="w-5 h-5 text-[#4F8CFF]" />
              </div>
              <h3 className="text-sm font-semibold text-white/80 mb-2">
                {feature.title}
              </h3>
              <p className="text-sm text-white/60 leading-relaxed">
                {feature.description}
              </p>
            </motion.div>
          ))}
        </motion.div>
      </section>

      {/* CTA */}
      <section className="relative px-6 md:px-12 pb-32">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="max-w-2xl mx-auto text-center p-12 rounded-3xl border border-white/[0.06] bg-white/[0.02] backdrop-blur-xl"
        >
          <h3 className="text-2xl md:text-3xl font-bold text-white/90 mb-4">
            See it before you set it up
          </h3>
          <p className="text-white/60 mb-8 text-sm">
            The demo needs no account, camera or API keys. Neither does scoring
            a recording of your own.
          </p>
          <Link
              href="/dashboard?demo=1"
              className="px-8 py-3.5 text-sm font-semibold rounded-2xl bg-gradient-to-r from-[#4F8CFF] to-[#8B5CF6] text-white shadow-2xl shadow-[#4F8CFF]/20"
            >
              Watch the demo
            </Link>
        </motion.div>
      </section>
    </div>
  );
}
