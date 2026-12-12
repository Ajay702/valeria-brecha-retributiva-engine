export type VerdictCode = "correct" | "likely" | "review" | "justified" | "ok" | "too_small";

export interface GroupRow {
  group: string;
  n_men: number;
  n_women: number;
  naive_monthly: number | null;
  naive_flag: boolean;
  raw_hourly: number | null;
  raw_flag: boolean;
  unexplained: number | null;
  ci: [number, number] | null;
  verdict: VerdictCode;
  verdict_text: string;
  flagged: boolean;
  explained: { factor: string; pp: number }[];
  planted: number;
  truth: number;
  story: string;
  draft_es: string;
}

export interface RegisterRow {
  group: string;
  concept: string;
  measure: "annual" | "hourly";
  men_n: number;
  women_n: number;
  men_mean: number | null;
  women_mean: number | null;
  men_median: number | null;
  women_median: number | null;
  mean_gap: number | null;
  median_gap: number | null;
  suppressed: boolean;
}

export interface Example {
  label: string;
  id: string;
  level: string;
  contract: string;
  active_days: number;
  monthly_avg: number;
  annual: number;
  hours: number;
  hourly: number;
  annual_fte: number;
  estimated_months: number;
  periods: [string, string][];
}

export interface Indicators {
  a_mean_gap: number | null;
  b_mean_gap_supplements: number | null;
  c_median_gap: number | null;
  d_median_gap_supplements: number | null;
  annual_mean_gap: number | null;
  annual_median_gap: number | null;
  e_share_receiving: { concept: string; men: number | null; women: number | null }[];
  f_quartiles: { quartile: number; n: number; women_pct: number; men_pct: number; min_hourly: number; max_hourly: number }[];
  g_by_group: { group: string; n_men: number; n_women: number; suppressed: boolean; mean_gap: number | null; median_gap: number | null; base_mean_gap: number | null; supplements_mean_gap: number | null }[];
}

export interface Demo {
  company: {
    name: string; year: number; workers: number; sites: string[]; groups: number; ft_annual_hours: number;
    pay_lines: number; hours_lines: number; estimated_month_share: number; women: number; men: number;
  };
  indicators: Indicators;
  groups: GroupRow[];
  register: RegisterRow[];
  concepts: { key: string; label: string }[];
  examples: Example[];
}

export interface Method {
  label: string; precision: number; recall: number; f1: number; tp: number; fp: number; fn: number;
  ci: { precision: [number, number]; recall: [number, number]; f1: [number, number] };
}

export interface Bench {
  companies: number; groups_total: number; groups_tested: number; groups_suppressed: number; positives: number;
  methods: Record<"naive_monthly" | "raw_hourly" | "engine" | "engine_strict", Method>;
  mae: number; mae_ci: [number, number]; mae_raw_hourly: number;
  coverage: { k: number; n: number; p: number; lo: number; hi: number };
  confounded_false_flags: { n: number; engine: [number, number, number] };
  naive_false_flag_groups: { n: number; engine: [number, number, number] };
  masked: { n: number; engine_recall: [number, number, number] };
  calibration: { planted: number; n: number; truth: number; engine: number; raw_hourly: number; naive_monthly: number; engine_flag_rate: number; coverage: number }[];
  misses: { company: number; group: string; n_men: number; n_women: number; planted: number; truth: number; unexplained: number; ci: [number, number]; raw_hourly: number | null; naive_monthly: number | null; verdict: VerdictCode }[];
}
