/** Messages sent by the backend. Mirrors backend/core/models.py. */

export interface SpeakingMetrics {
  eye_contact: number;
  head_stability: number;
  posture_score: number;
  facial_engagement: number;
  attention_intensity: number;
  filler_words: number;
  /** 0 until enough speech has been heard. */
  words_per_minute: number;
  /** The visual scores mean nothing while these are false. */
  face_detected: boolean;
  pose_detected: boolean;
  timestamp: number;
  source: "mediapipe" | "audio_only" | "simulated";
}

export interface CoachingFeedback {
  id: number;
  severity: "info" | "warning";
  headline: string;
  explanation: string;
  tip: string;
  timestamp: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: number;
  source: "text" | "voice" | "demo";
}

export interface TranscriptEntry {
  speaker: "user" | "agent";
  text: string;
  timestamp: number;
}

export interface ConversationState {
  is_user_speaking: boolean;
  is_agent_speaking: boolean;
  turn_count: number;
}

export interface SystemStatus {
  source: "live" | "simulated";
  frames_processed: number;
  session_state?: "init" | "ready" | "active" | "degraded" | "failed";
  session_mode?: "multimodal" | "audio_only" | "video_only" | "unavailable";
  health?: { video: boolean; audio: boolean; model: boolean };
  analysis_latency_ms?: number;
}
