export type Idea = {
  platform: "instagram" | "youtube" | "twitter";
  hook: string;
  topic: string;
  angle: string;
  script_outline?: string | null;
  evidence_source?: string | null;
  evidence_title?: string | null;
  evidence_url?: string | null;
  evidence_summary?: string | null;
  evidence_metrics?: Record<string, number | string> | null;
  idea_score?: number | null;
};

export type Insights = {
  analysis_method?: {
    topic_detection?: string;
    hook_detection?: string;
    narrative_detection?: string;
    deduplication?: string;
    engagement_normalization?: string;
    trend_window_days?: number;
    future_improvements?: string[];
    demo_notes?: string[];
  };
  counts_by_source: Record<string, number>;
  engagement_filtering?: {
    method: string;
    formula: string;
    retained_items: number;
    windowed_items?: number;
    deduped_items?: number;
    duplicates_removed?: number;
  };
  top_topics: string[];
  topic_trends?: Array<{ topic: string; mentions: number }>;
  top_hooks: string[];
  viral_hook_patterns?: string[];
  storytelling_structures?: string[];
  narrative_patterns: string[];
  sample_titles: string[];
};

export type SourceItem = {
  title: string;
  url: string;
  engagement: number;
};

export type GeneratorOutput = {
  generated_at: string;
  source_failures: Record<string, string>;
  total_items: number;
  insights: Insights;
  items_by_source: Record<string, SourceItem[]>;
  ideas: Idea[];
};
