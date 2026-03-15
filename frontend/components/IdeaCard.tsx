"use client";

import type { CSSProperties } from "react";
import { Idea } from "@/lib/types";

const platformMeta: Record<Idea["platform"], { label: string; color: string }> = {
  instagram: { label: "Instagram Reel", color: "bg-emerald-100 text-emerald-800" },
  youtube: { label: "YouTube Video", color: "bg-orange-100 text-orange-800" },
  twitter: { label: "Twitter Thread", color: "bg-sky-100 text-sky-800" }
};

type Props = {
  idea: Idea;
  index: number;
};

export default function IdeaCard({ idea, index }: Props) {
  const meta = platformMeta[idea.platform];
  const metrics = idea.evidence_metrics || null;
  const clampTitle: CSSProperties = {
    display: "-webkit-box",
    WebkitLineClamp: 4,
    WebkitBoxOrient: "vertical",
    overflow: "hidden"
  };
  const clampText: CSSProperties = {
    display: "-webkit-box",
    WebkitLineClamp: 3,
    WebkitBoxOrient: "vertical",
    overflow: "hidden"
  };

  return (
    <article
      className="h-full rounded-2xl border border-slate-200 bg-white p-4 shadow-glow animate-riseIn"
      style={{ animationDelay: `${index * 70}ms` }}
    >
      <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${meta.color}`}>
        {meta.label}
      </span>
      <h3 className="mt-3 text-base font-semibold text-slate-900" style={clampTitle}>{idea.hook}</h3>
      {typeof idea.idea_score === "number" ? (
        <p className="mt-1 text-xs font-semibold text-emerald-700">Idea Score: {idea.idea_score.toFixed(2)} / 10</p>
      ) : null}
      <p className="mt-2 text-sm text-slate-700">
        <span className="font-semibold text-slate-900">Topic:</span> {idea.topic}
      </p>
      <p className="mt-1 text-sm text-slate-700" style={clampText}>
        <span className="font-semibold text-slate-900">Angle:</span> {idea.angle}
      </p>
      {idea.evidence_summary || idea.evidence_title ? (
        <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-2 text-xs text-slate-700">
          <p>
            <span className="font-semibold text-slate-900">Evidence:</span>{" "}
            {idea.evidence_source || "source"}
          </p>
          <p className="mt-1 text-slate-700" style={clampText}>{idea.evidence_summary || idea.evidence_title}</p>
          {metrics ? (
            <div className="mt-2 grid grid-cols-2 gap-1 text-[11px] text-slate-600">
              {Object.entries(metrics).map(([key, value]) => (
                <p key={key}>
                  <span className="font-semibold text-slate-700">{labelForMetric(key)}:</span>{" "}
                  {formatMetric(value)}
                </p>
              ))}
            </div>
          ) : null}
          {idea.evidence_url ? (
            <a
              href={idea.evidence_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 block text-[11px] text-slate-600 underline hover:text-emerald-700"
            >
              View original source
            </a>
          ) : null}
        </div>
      ) : null}
      {idea.script_outline ? (
        <details className="mt-2 rounded-xl border border-slate-200 bg-slate-50 p-2">
          <summary className="cursor-pointer text-xs font-semibold text-slate-700">View Script Outline</summary>
          <pre className="mt-2 max-h-36 overflow-y-auto whitespace-pre-wrap text-[11px] text-slate-700">
            {idea.script_outline}
          </pre>
        </details>
      ) : null}
    </article>
  );
}

function formatMetric(value: number | string): string {
  if (typeof value === "string") return value;
  if (!Number.isFinite(value)) return "-";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return String(Math.round(value));
}

function labelForMetric(key: string): string {
  const labels: Record<string, string> = {
    likes: "Likes",
    retweets: "Retweets",
    comments: "Comments",
    upvotes: "Upvotes",
    views: "Views",
    engagement: "Engagement",
  };
  return labels[key] || key;
}
