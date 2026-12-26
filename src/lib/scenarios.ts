import { MessageSquare, Mic, Presentation, Rocket, Swords, type LucideIcon } from "lucide-react";

export type BadgeColor = "blue" | "violet" | "green" | "warning" | "neutral";

export interface Scenario {
  /** Must match a key of SCENARIOS in backend/processing/coaching.py. */
  name: string;
  description: string;
  /** Shown on the dashboard to get the speaker going. */
  prompt: string;
  icon: LucideIcon;
  color: string;
  badge: BadgeColor;
  duration: string;
}

export const SCENARIOS: Scenario[] = [
  {
    name: "Free Practice",
    description: "Open-ended. Talk about anything and get coached on delivery.",
    prompt: "Pick any topic you know well and explain it to someone who doesn't.",
    icon: Mic,
    color: "#22C55E",
    badge: "green",
    duration: "Any length",
  },
  {
    name: "Job Interview",
    description: "The coach plays the interviewer and pushes for concrete examples.",
    prompt: "Tell me about a time you had to deliver something with too little time.",
    icon: MessageSquare,
    color: "#4F8CFF",
    badge: "blue",
    duration: "5–10 min",
  },
  {
    name: "Startup Pitch",
    description: "Pitch to a sceptical investor who questions your weakest claim.",
    prompt: "In 60 seconds: the problem, your solution, who pays, and your ask.",
    icon: Rocket,
    color: "#8B5CF6",
    badge: "violet",
    duration: "3–5 min",
  },
  {
    name: "MUN Debate",
    description: "Open formally as a delegate, then rebut a counter-argument.",
    prompt: "Honourable chair, fellow delegates… state your country's position and why.",
    icon: Swords,
    color: "#F59E0B",
    badge: "warning",
    duration: "5–15 min",
  },
  {
    name: "Presentation",
    description: "Present to an attentive audience, with focus on structure.",
    prompt: "Open with your main message, then give the three points that prove it.",
    icon: Presentation,
    color: "#EC4899",
    badge: "neutral",
    duration: "5–20 min",
  },
];

export const DEFAULT_SCENARIO = SCENARIOS[0];

export function findScenario(name: string | null | undefined): Scenario | undefined {
  return SCENARIOS.find((s) => s.name === name);
}
