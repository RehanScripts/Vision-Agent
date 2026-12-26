"use client";

import { useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Film, Loader2, Play, Upload, X } from "lucide-react";
import ScoreChart from "@/components/analytics/ScoreChart";
import GlassCard from "@/components/ui/GlassCard";
import { API_URL, errorFrom } from "@/lib/config";
import { formatDuration, SCORES, show } from "@/lib/metrics";
import { scoreOf } from "@/lib/sessionRecorder";
import { addSession, type MetricAverages, type TimelinePoint } from "@/lib/sessionStore";
import { cn } from "@/lib/utils";

const MAX_MB = 200;

interface AnalysisResponse {
  video_info: {
    duration_s: number;
    resolution: string;
    frames_analyzed: number;
    face_visible_pct: number;
    truncated: boolean;
  };
  metrics: Omit<MetricAverages, "words_per_minute"> & { overall_score: number };
  timeline: Array<Omit<MetricAverages, "words_per_minute"> & { time_s: number }>;
}

interface Result {
  info: AnalysisResponse["video_info"];
  metrics: MetricAverages;
  score: number | null;
  timeline: TimelinePoint[];
}

type State =
  | { step: "empty"; error?: string }
  | { step: "selected"; file: File; url: string }
  | { step: "working"; uploaded: number }
  | { step: "done"; name: string; result: Result };

/** POST with upload progress, which fetch() still can't report. */
function upload(file: File, onProgress: (fraction: number) => void, signal: AbortSignal) {
  return new Promise<AnalysisResponse>((resolve, reject) => {
    const body = new FormData();
    body.append("file", file);
    const xhr = new XMLHttpRequest();
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () =>
      xhr.status === 200
        ? resolve(xhr.response)
        : reject(new Error(errorFrom(xhr.response, `The server returned an error (${xhr.status}).`)));
    xhr.onerror = () => reject(new Error("Can't reach the server. Is the Python backend running?"));
    signal.addEventListener("abort", () => xhr.abort());
    xhr.open("POST", `${API_URL}/analyze-video`);
    xhr.send(body);
  });
}

function toResult({ video_info, metrics, timeline }: AnalysisResponse): Result {
  const averages: MetricAverages = {
    eye_contact: metrics.eye_contact,
    head_stability: metrics.head_stability,
    posture_score: metrics.posture_score,
    facial_engagement: metrics.facial_engagement,
    words_per_minute: null,
  };
  // About 60 points: enough for the chart, small enough to keep in history.
  const every = Math.ceil(timeline.length / 60);
  return {
    info: video_info,
    metrics: averages,
    score: scoreOf(averages),
    timeline: timeline
      .filter((_, i) => i % every === 0)
      .map(({ time_s, ...p }) => ({
        time: time_s,
        eye_contact: p.eye_contact,
        head_stability: p.head_stability,
        posture_score: p.posture_score,
        facial_engagement: p.facial_engagement,
        words_per_minute: null,
      })),
  };
}

export default function VideoUploadPanel() {
  const [state, setState] = useState<State>({ step: "empty" });
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const previewUrl = state.step === "selected" ? state.url : null;

  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => () => void (previewUrl && URL.revokeObjectURL(previewUrl)), [previewUrl]);

  const choose = (file: File | undefined) => {
    if (!file) return;
    if (!file.type.startsWith("video/")) return setState({ step: "empty", error: "That isn't a video file." });
    if (file.size > MAX_MB * 1024 * 1024) {
      return setState({ step: "empty", error: `That video is over ${MAX_MB} MB. Try a shorter one.` });
    }
    setState({ step: "selected", file, url: URL.createObjectURL(file) });
  };

  const analyze = async (file: File) => {
    const abort = new AbortController();
    abortRef.current = abort;
    setState({ step: "working", uploaded: 0 });
    try {
      const response = await upload(file, (uploaded) => setState({ step: "working", uploaded }), abort.signal);
      const result = toResult(response);
      setState({ step: "done", name: file.name, result });
      addSession({
        title: file.name,
        scenario: null,
        source: "upload",
        durationSeconds: Math.round(result.info.duration_s),
        score: result.score,
        metrics: result.metrics,
        fillerWords: null,
        timeline: result.timeline,
      });
    } catch (e) {
      setState({ step: "empty", error: e instanceof Error ? e.message : "The analysis failed." });
    }
  };

  return (
    <GlassCard className="overflow-hidden" hover={false}>
      <div className="flex items-center gap-2 px-5 py-4 border-b border-white/[0.06]">
        <Film className="w-4 h-4 text-[#A78BFA]" />
        <h2 className="text-sm font-semibold text-white/80">Analyse a recording</h2>
        <p className="ml-auto text-xs text-white/50 hidden sm:block">Runs on your own server. No API keys needed.</p>
      </div>

      {state.step === "empty" && (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            choose(e.dataTransfer.files[0]);
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          className={cn(
            "w-full flex flex-col items-center justify-center gap-3 p-10 min-h-[200px] transition-colors",
            dragging ? "bg-[#8B5CF6]/10" : "hover:bg-white/[0.02]",
          )}
        >
          <Upload className="w-7 h-7 text-[#A78BFA]" />
          <span className="text-sm text-white/80">Drop a video here, or click to choose one</span>
          <span className="text-xs text-white/50">
            MP4, WebM or MOV up to {MAX_MB} MB. Scores eye contact, posture, stability and engagement.
          </span>
          {state.error && (
            <span role="alert" className="flex items-center gap-2 text-sm text-[#F87171]">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" /> {state.error}
            </span>
          )}
        </button>
      )}
      <input
        ref={inputRef}
        type="file"
        accept="video/*"
        className="hidden"
        aria-label="Choose a video"
        onChange={(e) => {
          choose(e.target.files?.[0]);
          e.target.value = "";
        }}
      />

      {state.step === "selected" && (
        <div className="p-5 flex flex-col md:flex-row gap-5 items-center">
          <video src={state.url} className="w-full md:w-80 max-h-64 rounded-xl bg-black" controls playsInline />
          <div className="min-w-0 flex-1 w-full">
            <p className="text-sm text-white/90 truncate">{state.file.name}</p>
            <p className="text-xs text-white/50 mt-1">{(state.file.size / 1024 / 1024).toFixed(1)} MB</p>
            <div className="flex gap-2 mt-4">
              <button
                onClick={() => analyze(state.file)}
                className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium rounded-lg bg-[#7C3AED] text-white hover:bg-[#6D28D9] transition-colors"
              >
                <Play className="w-3.5 h-3.5" /> Analyse
              </button>
              <button
                onClick={() => setState({ step: "empty" })}
                className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium rounded-lg bg-white/[0.06] text-white/70 hover:bg-white/10 transition-colors"
              >
                <X className="w-3.5 h-3.5" /> Choose another
              </button>
            </div>
          </div>
        </div>
      )}

      {state.step === "working" && (
        <div role="status" className="flex flex-col items-center justify-center gap-4 p-10 min-h-[200px]">
          <Loader2 className="w-8 h-8 text-[#A78BFA] animate-spin" />
          <p className="text-sm text-white/80">
            {state.uploaded < 1
              ? `Uploading, ${Math.round(state.uploaded * 100)}%`
              : "Analysing. This takes a few seconds per minute of video."}
          </p>
        </div>
      )}

      {state.step === "done" && (
        <div className="p-5 space-y-5">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-white/60">
            <CheckCircle2 className="w-4 h-4 text-[#22C55E]" />
            <span className="text-white/90 truncate max-w-[16rem]">{state.name}</span>
            <span>
              {formatDuration(state.result.info.duration_s)}, {state.result.info.resolution},{" "}
              {state.result.info.frames_analyzed} frames checked, face visible in{" "}
              {state.result.info.face_visible_pct}%
            </span>
            <span>Saved to history</span>
            <button
              onClick={() => setState({ step: "empty" })}
              className="ml-auto text-[#A78BFA] hover:text-white transition-colors"
            >
              Analyse another
            </button>
          </div>
          {state.result.info.truncated && (
            <p className="text-xs text-[#F59E0B]">This video is long, so only the first 10 minutes were analysed.</p>
          )}
          <ScoreRow score={state.result.score} metrics={state.result.metrics} />
          <ScoreChart
            points={state.result.timeline.map((p) => ({ ...p, label: formatDuration(p.time) }))}
            height={200}
          />
        </div>
      )}
    </GlassCard>
  );
}

export function ScoreRow({ score, metrics }: { score: number | null; metrics: MetricAverages }) {
  return (
    <dl className="grid grid-cols-2 sm:grid-cols-5 gap-3">
      <div className="rounded-xl bg-white/[0.05] p-3 col-span-2 sm:col-span-1">
        <dt className="text-xs text-white/60">Overall</dt>
        <dd className="text-2xl font-bold text-white mt-1">{show(score)}</dd>
      </div>
      {SCORES.map(({ key, label, color }) => (
        <div key={key} className="rounded-xl bg-white/[0.03] p-3">
          <dt className="flex items-center gap-1.5 text-xs text-white/60">
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} /> {label}
          </dt>
          <dd className="text-2xl font-semibold text-white/90 mt-1">{show(metrics[key])}</dd>
        </div>
      ))}
    </dl>
  );
}
