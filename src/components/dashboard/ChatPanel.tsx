"use client";

import { useEffect, useRef, useState } from "react";
import { MessageSquare, Mic, Send, Volume2 } from "lucide-react";
import GlassCard from "@/components/ui/GlassCard";
import type { ChatMessage, ConversationState, TranscriptEntry } from "@/lib/types";
import { cn } from "@/lib/utils";

interface ChatPanelProps {
  messages: ChatMessage[];
  transcript: TranscriptEntry[];
  conversation: ConversationState | null;
  active: boolean;
  onSend: (text: string) => void;
}

const time = (seconds: number) =>
  new Date(seconds * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export default function ChatPanel({ messages, transcript, conversation, active, onSend }: ChatPanelProps) {
  const [tab, setTab] = useState<"chat" | "transcript">("chat");
  const [draft, setDraft] = useState("");
  const listRef = useRef<HTMLDivElement>(null);

  // Follow new messages by scrolling the list only; scrollIntoView would move the whole page.
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, transcript, tab]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!draft.trim()) return;
    onSend(draft.trim());
    setDraft("");
  };

  const tabs = [
    { id: "chat", label: "Chat", count: messages.length },
    { id: "transcript", label: "Transcript", count: transcript.length },
  ] as const;

  return (
    <GlassCard className="flex flex-col h-[380px]" hover={false}>
      <div className="flex items-center gap-1 px-5 pt-3 border-b border-white/[0.06]">
        <MessageSquare className="w-4 h-4 text-[#8B5CF6] mr-2 mb-2" />
        {tabs.map(({ id, label, count }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            aria-pressed={tab === id}
            className={cn(
              "px-3 pb-3 pt-1 text-sm font-medium border-b-2 -mb-px transition-colors",
              tab === id
                ? "text-white/90 border-[#8B5CF6]"
                : "text-white/50 border-transparent hover:text-white/70",
            )}
          >
            {label} {count > 0 && <span className="text-xs text-white/40">{count}</span>}
          </button>
        ))}
        <span className="ml-auto flex items-center gap-1.5 text-xs pb-2 text-white/60">
          {conversation?.is_agent_speaking ? (
            <>
              <Volume2 className="w-3.5 h-3.5 text-[#8B5CF6]" /> Coach speaking
            </>
          ) : conversation?.is_user_speaking ? (
            <>
              <Mic className="w-3.5 h-3.5 text-[#4F8CFF]" /> You&apos;re speaking
            </>
          ) : null}
        </span>
      </div>

      <div ref={listRef} className="flex-1 overflow-y-auto p-4 space-y-3">
        {tab === "chat" ? (
          messages.length === 0 ? (
            <Empty>{active ? "Say something, or type a question below." : "Your conversation with the coach appears here."}</Empty>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={cn("flex", m.role === "user" && "justify-end")}>
                <div
                  className={cn(
                    "max-w-[85%] rounded-2xl px-3.5 py-2",
                    m.role === "user" ? "bg-[#4F8CFF]/15 rounded-br-md" : "bg-white/[0.06] rounded-bl-md",
                  )}
                >
                  <p className="text-sm text-white/90 leading-snug">{m.content}</p>
                  <p className="text-[11px] text-white/40 mt-0.5">
                    {m.role === "user" ? "You" : "Coach"}, {time(m.timestamp)}
                    {m.source === "voice" && ", spoken"}
                  </p>
                </div>
              </div>
            ))
          )
        ) : transcript.length === 0 ? (
          <Empty>{active ? "Waiting for speech…" : "Everything said in a session is written down here."}</Empty>
        ) : (
          transcript.map((entry, i) => (
            <p key={`${entry.timestamp}-${i}`} className="text-sm text-white/80 leading-snug">
              <span className={cn("font-medium mr-2", entry.speaker === "user" ? "text-[#4F8CFF]" : "text-[#A78BFA]")}>
                {entry.speaker === "user" ? "You" : "Coach"}
              </span>
              {entry.text}
            </p>
          ))
        )}
      </div>

      <form onSubmit={submit} className="flex gap-2 p-3 border-t border-white/[0.06]">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={!active}
          maxLength={2000}
          aria-label="Message to the coach"
          placeholder={active ? "Ask the coach something…" : "Start a session to chat"}
          className="flex-1 min-w-0 bg-white/[0.04] border border-white/10 rounded-lg px-3 py-2 text-sm text-white/90 placeholder:text-white/40 focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/40 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={!active || !draft.trim()}
          aria-label="Send"
          className="px-3 rounded-lg bg-[#8B5CF6]/20 text-[#A78BFA] hover:bg-[#8B5CF6]/30 transition-colors disabled:opacity-30"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </GlassCard>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="text-xs text-white/50 text-center pt-16">{children}</p>;
}
