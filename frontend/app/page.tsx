"use client";

import { ChangeEvent, FormEvent, useMemo, useState } from "react";
import IdeaCard from "@/components/IdeaCard";
import { GeneratorOutput, Idea, SourceItem } from "@/lib/types";

type FormState = {
  youtubeQuery: string;
  twitterQuery: string;
  subreddit: string;
  youtubeLimit: number;
  redditLimit: number;
  twitterLimit: number;
  newsLimit: number;
  model: string;
};

const initialState: FormState = {
  youtubeQuery: "crypto news india",
  twitterQuery: "(crypto OR bitcoin OR ethereum) lang:en",
  subreddit: "CryptoCurrency",
  youtubeLimit: 30,
  redditLimit: 40,
  twitterLimit: 60,
  newsLimit: 30,
  model: "llama3.2"
};

export default function HomePage() {
  const [form, setForm] = useState<FormState>(initialState);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>("");
  const [data, setData] = useState<GeneratorOutput | null>(null);
  const [activePlatform, setActivePlatform] = useState<"all" | Idea["platform"]>("all");
  const [copiedMethodology, setCopiedMethodology] = useState(false);

  const ideasByPlatform = useMemo(() => {
    const groups: Record<Idea["platform"], Idea[]> = {
      instagram: [],
      youtube: [],
      twitter: []
    };

    for (const idea of data?.ideas || []) {
      const platform = idea.platform;
      if (platform === "instagram" || platform === "youtube" || platform === "twitter") {
        groups[platform].push(idea);
      }
    }

    return groups;
  }, [data]);

  const topicTrends = useMemo(() => {
    if (!data?.insights.topic_trends?.length) return [];
    return data.insights.topic_trends;
  }, [data]);

  const visiblePlatforms = useMemo(() => {
    if (activePlatform === "all") return ["instagram", "youtube", "twitter"] as const;
    return [activePlatform] as const;
  }, [activePlatform]);

  const methodologyCopyText = useMemo(() => {
    const method = data?.insights.analysis_method;
    if (!method) return "";

    const lines: string[] = [
      "Methodology",
      `- Topic detection: ${method.topic_detection || "-"}`,
      `- Hook detection: ${method.hook_detection || "-"}`,
      `- Narrative detection: ${method.narrative_detection || "-"}`,
      `- Deduplication: ${method.deduplication || "-"}`,
      `- Engagement normalization: ${method.engagement_normalization || "-"}`,
      `- Trend window: ${method.trend_window_days ? `${method.trend_window_days} days` : "-"}`,
    ];

    if ((method.future_improvements || []).length > 0) {
      lines.push("", "Next Iteration");
      for (const item of method.future_improvements || []) {
        lines.push(`- ${item}`);
      }
    }

    if ((method.demo_notes || []).length > 0) {
      lines.push("", "Demo Note");
      for (const item of method.demo_notes || []) {
        lines.push(`- ${item}`);
      }
    }

    return lines.join("\n");
  }, [data]);

  async function handleCopyMethodology() {
    if (!methodologyCopyText) return;

    const markCopied = () => {
      setCopiedMethodology(true);
      setTimeout(() => setCopiedMethodology(false), 2000);
    };

    try {
      await navigator.clipboard.writeText(methodologyCopyText);
      markCopied();
      return;
    } catch {
      try {
        const textarea = document.createElement("textarea");
        textarea.value = methodologyCopyText;
        textarea.setAttribute("readonly", "");
        textarea.style.position = "absolute";
        textarea.style.left = "-9999px";
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        document.body.removeChild(textarea);
        markCopied();
      } catch {
        setError("Copy failed. Please copy the methodology text manually.");
      }
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form)
      });

      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload?.details || "Unknown server error");
      }

      setData(payload as GeneratorOutput);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  function updateText<K extends keyof FormState>(key: K) {
    return (e: ChangeEvent<HTMLInputElement>) => {
      setForm({ ...form, [key]: e.target.value });
    };
  }

  function updateNumber<K extends keyof FormState>(key: K) {
    return (e: ChangeEvent<HTMLInputElement>) => {
      setForm({ ...form, [key]: Number(e.target.value) });
    };
  }

  return (
    <main className="grid-stripes min-h-screen px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <section className="rounded-3xl border border-slate-200 bg-white/85 p-6 shadow-glow backdrop-blur sm:p-8">
          <p className="mono text-xs uppercase tracking-[0.18em] text-slate-500">AI Workflow Studio</p>
          <h1 className="mt-3 text-3xl font-bold leading-tight text-slate-900 sm:text-5xl">
            Viral Crypto Idea Generator
          </h1>
          <p className="mt-4 max-w-3xl text-sm text-slate-700 sm:text-base">
            Collects YouTube, Reddit, X, and crypto news/blog trends from your Python pipeline, detects hooks and narratives, then returns platform-ready ideas.
          </p>

          <form onSubmit={handleSubmit} className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-sm text-slate-700">
              YouTube query
              <input
                value={form.youtubeQuery}
                onChange={updateText("youtubeQuery")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              Twitter query
              <input
                value={form.twitterQuery}
                onChange={updateText("twitterQuery")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              Subreddit
              <input
                value={form.subreddit}
                onChange={updateText("subreddit")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              Ollama model
              <input
                value={form.model}
                onChange={updateText("model")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              YouTube limit
              <input
                type="number"
                min={5}
                max={100}
                value={form.youtubeLimit}
                onChange={updateNumber("youtubeLimit")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              Reddit limit
              <input
                type="number"
                min={5}
                max={200}
                value={form.redditLimit}
                onChange={updateNumber("redditLimit")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              Twitter limit
              <input
                type="number"
                min={5}
                max={200}
                value={form.twitterLimit}
                onChange={updateNumber("twitterLimit")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <label className="text-sm text-slate-700">
              News/blog limit
              <input
                type="number"
                min={5}
                max={200}
                value={form.newsLimit}
                onChange={updateNumber("newsLimit")}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none ring-emerald-300 focus:ring"
              />
            </label>

            <div className="flex items-end">
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? "Generating..." : "Generate Ideas"}
              </button>
            </div>
          </form>

          {error ? (
            <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>
          ) : null}

          {data ? (
            <div className="mt-6 grid gap-3 sm:grid-cols-3">
              <Stat title="Collected items" value={String(data.total_items)} />
              <Stat title="Top topics" value={data.insights.top_topics.slice(0, 4).join(", ")} />
              <Stat title="Narratives" value={data.insights.narrative_patterns.join(", ")} />
            </div>
          ) : null}

          {data ? (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
              <span>
                Generated at {new Date(data.generated_at).toLocaleString()}
              </span>
              <span>
                Retained after filtering: {data.insights.engagement_filtering?.retained_items ?? "-"}
              </span>
            </div>
          ) : null}

          {data ? (
            <div className="mt-4 grid gap-3 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <p className="mono text-[11px] uppercase tracking-[0.12em] text-slate-500">Viral Hook Patterns</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(data.insights.viral_hook_patterns || []).slice(0, 8).map((pattern) => (
                    <span key={pattern} className="rounded-full border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700">
                      {pattern}
                    </span>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <p className="mono text-[11px] uppercase tracking-[0.12em] text-slate-500">Engagement Filtering</p>
                <p className="mt-1 text-xs text-slate-700">
                  {data.insights.engagement_filtering?.method || "weighted engagement score"}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {data.insights.engagement_filtering?.formula || "likes*1 + comments*2 + shares*3 + views*0.1"}
                </p>
                <p className="mt-2 text-[11px] text-slate-500">
                  Story structures: {(data.insights.storytelling_structures || []).slice(0, 4).join(", ") || "-"}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Windowed items: {data.insights.engagement_filtering?.windowed_items ?? "-"} | Deduped: {data.insights.engagement_filtering?.deduped_items ?? "-"} | Removed duplicates: {data.insights.engagement_filtering?.duplicates_removed ?? "-"}
                </p>
              </div>
            </div>
          ) : null}

          {data?.insights.analysis_method ? (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="mono text-[11px] uppercase tracking-[0.12em] text-slate-500">Methodology</p>
                <button
                  type="button"
                  onClick={handleCopyMethodology}
                  disabled={!methodologyCopyText}
                  className="rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 transition hover:border-slate-400 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {copiedMethodology ? "Copied" : "Copy methodology"}
                </button>
              </div>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <MethodRow label="Topic detection" value={data.insights.analysis_method.topic_detection} />
                <MethodRow label="Hook detection" value={data.insights.analysis_method.hook_detection} />
                <MethodRow label="Narrative detection" value={data.insights.analysis_method.narrative_detection} />
                <MethodRow label="Deduplication" value={data.insights.analysis_method.deduplication} />
                <MethodRow label="Engagement normalization" value={data.insights.analysis_method.engagement_normalization} />
                <MethodRow
                  label="Trend window"
                  value={
                    data.insights.analysis_method.trend_window_days
                      ? `${data.insights.analysis_method.trend_window_days} days`
                      : "-"
                  }
                />
              </div>

              {(data.insights.analysis_method.future_improvements || []).length > 0 ? (
                <div className="mt-4 rounded-lg border border-slate-200 bg-white p-3">
                  <p className="text-[10px] uppercase tracking-[0.08em] text-slate-500">Next Iteration</p>
                  <ul className="mt-2 space-y-1 text-xs text-slate-700">
                    {(data.insights.analysis_method.future_improvements || []).map((item, idx) => (
                      <li key={`future-${idx}`}>• {item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {(data.insights.analysis_method.demo_notes || []).length > 0 ? (
                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <p className="text-[10px] uppercase tracking-[0.08em] text-amber-700">Demo Note</p>
                  <ul className="mt-2 space-y-1 text-xs text-amber-900">
                    {(data.insights.analysis_method.demo_notes || []).map((item, idx) => (
                      <li key={`note-${idx}`}>• {item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          ) : null}

          {data && topicTrends.length > 0 ? (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p className="mono text-[11px] uppercase tracking-[0.12em] text-slate-500">Trending Crypto Topics</p>
              <div className="mt-3 space-y-2">
                {topicTrends.map((row) => (
                  <TrendBar key={row.topic} topic={row.topic} mentions={row.mentions} max={topicTrends[0].mentions} />
                ))}
              </div>
            </div>
          ) : null}
        </section>

        {data ? (
          <section className="mt-8">
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <PlatformChip
                label="All"
                active={activePlatform === "all"}
                onClick={() => setActivePlatform("all")}
              />
              <PlatformChip
                label="Instagram"
                active={activePlatform === "instagram"}
                onClick={() => setActivePlatform("instagram")}
              />
              <PlatformChip
                label="YouTube"
                active={activePlatform === "youtube"}
                onClick={() => setActivePlatform("youtube")}
              />
              <PlatformChip
                label="Twitter"
                active={activePlatform === "twitter"}
                onClick={() => setActivePlatform("twitter")}
              />
            </div>
            <div className="space-y-8 pb-10">
              {visiblePlatforms.includes("instagram") ? (
                <IdeaSection title="Instagram Reels" ideas={ideasByPlatform.instagram} />
              ) : null}
              {visiblePlatforms.includes("youtube") ? (
                <IdeaSection title="YouTube Videos" ideas={ideasByPlatform.youtube} />
              ) : null}
              {visiblePlatforms.includes("twitter") ? (
                <IdeaSection title="Twitter Threads" ideas={ideasByPlatform.twitter} />
              ) : null}

              <section>
                <h2 className="text-2xl font-bold text-slate-900">Extracted Content</h2>
                <p className="mt-1 text-sm text-slate-600">Source items used for analysis and idea generation.</p>
                <div className="mt-4">
                  <SourcePanel itemsBySource={data.items_by_source ?? {}} />
                </div>
              </section>
            </div>
          </section>
        ) : null}
      </div>
    </main>
  );
}

function IdeaSection({ title, ideas }: { title: string; ideas: Idea[] }) {
  return (
    <section>
      <h2 className="text-2xl font-bold text-slate-900">{title}</h2>
      {ideas.length > 0 ? (
        <div className="mt-4 grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {ideas.map((idea, idx) => (
            <IdeaCard key={`${idea.platform}-${idx}-${idea.hook}`} idea={idea} index={idx} />
          ))}
        </div>
      ) : (
        <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600">
          No ideas in this platform for the current run.
        </div>
      )}
    </section>
  );
}

function Stat({ title, value }: { title: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
      <p className="mono text-[11px] uppercase tracking-[0.12em] text-slate-500">{title}</p>
      <p className="mt-1 text-sm font-semibold text-slate-800">{value || "-"}</p>
    </div>
  );
}

function PlatformChip({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
        active
          ? "border-emerald-400 bg-emerald-50 text-emerald-700"
          : "border-slate-300 bg-white text-slate-600 hover:border-slate-400"
      }`}
    >
      {label}
    </button>
  );
}

function TrendBar({ topic, mentions, max }: { topic: string; mentions: number; max: number }) {
  const width = max > 0 ? Math.max(6, Math.round((mentions / max) * 100)) : 0;
  return (
    <div className="grid grid-cols-[96px_1fr_40px] items-center gap-2">
      <span className="text-xs font-medium text-slate-700">{topic}</span>
      <div className="h-2 rounded-full bg-slate-200">
        <div className="h-2 rounded-full bg-emerald-500" style={{ width: `${width}%` }} />
      </div>
      <span className="text-right text-xs text-slate-500">{mentions}</span>
    </div>
  );
}

function MethodRow({ label, value }: { label: string; value?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2">
      <p className="text-[10px] uppercase tracking-[0.08em] text-slate-500">{label}</p>
      <p className="mt-1 text-xs text-slate-700">{value || "-"}</p>
    </div>
  );
}

const SOURCE_META: Record<string, { label: string; color: string; icon: string }> = {
  youtube:  { label: "YouTube",  color: "bg-red-100 text-red-700 border-red-200",     icon: "▶" },
  reddit:   { label: "Reddit",   color: "bg-orange-100 text-orange-700 border-orange-200", icon: "◈" },
  twitter:  { label: "X / Twitter", color: "bg-sky-100 text-sky-700 border-sky-200",  icon: "✦" },
  news:     { label: "News & Blogs", color: "bg-emerald-100 text-emerald-700 border-emerald-200", icon: "◉" },
};

function SourcePanel({ itemsBySource }: { itemsBySource: Record<string, SourceItem[]> }) {
  const sources = Object.keys(SOURCE_META).filter(
    (s) => Array.isArray(itemsBySource[s]) && itemsBySource[s].length > 0
  );

  if (sources.length === 0) return null;

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {sources.map((source) => (
        <div key={source} className="rounded-2xl border border-slate-200 bg-white/90 shadow-glow backdrop-blur">
          <SourceSection source={source} items={itemsBySource[source]} />
        </div>
      ))}
    </div>
  );
}

function SourceSection({ source, items }: { source: string; items: SourceItem[] }) {
  const [open, setOpen] = useState(source === "youtube");
  const meta = SOURCE_META[source] ?? { label: source, color: "bg-slate-100 text-slate-700 border-slate-200", icon: "●" };

  return (
    <div>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-5 py-3 text-left transition hover:bg-slate-50"
      >
        <span className="flex items-center gap-2">
          <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${meta.color}`}>
            {meta.icon} {meta.label}
          </span>
          <span className="text-xs text-slate-400">{items.length} items</span>
        </span>
        <span className="text-slate-400 transition-transform" style={{ transform: open ? "rotate(180deg)" : "rotate(0deg)" }}>
          ▾
        </span>
      </button>

      {open && (
        <ul className="max-h-72 overflow-y-auto px-5 pb-3">
          {items.map((item, idx) => (
            <li key={idx} className="border-b border-slate-50 py-2 last:border-0">
              {item.url ? (
                <a
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block text-xs leading-snug text-slate-700 hover:text-emerald-700 hover:underline"
                >
                  {item.title}
                </a>
              ) : (
                <p className="text-xs leading-snug text-slate-700">{item.title}</p>
              )}
              {item.engagement > 0 && (
                <p className="mt-0.5 text-[10px] text-slate-400">
                  #{idx + 1} by engagement · {formatCompact(item.engagement)}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function formatCompact(value: number): string {
  if (!Number.isFinite(value)) return "-";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return String(Math.round(value));
}
