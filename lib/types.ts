export type CoverageStatus = "covered" | "in_progress" | "not_covered";
export type Tier = "A" | "B" | "C" | "D" | "NR";
export type Layer =
  | "completeness"
  | "consistency"
  | "assurance"
  | "commitment_gap"
  | "specificity"
  | "taxonomy_alignment"
  | "overall";

export interface Issuer {
  ticker: string;
  name: string;
  former_name?: string | null;
  sector_idx: string;
  subsector_idx?: string | null;
  is_soe: boolean;
  universe_tag: string[];
  coverage_status: CoverageStatus;
  coverage_since?: string | null;
}

export interface Document {
  doc_id: string;
  ticker: string;
  doc_type: "annual_report" | "sustainability_report" | "idx_financials" | "other";
  fiscal_year: number;
  language: string;
  title?: string | null;
  source_url?: string | null;
  sha256: string;
  page_count?: number | null;
  assurance_provider?: string | null;
  assurance_level?: "reasonable" | "limited" | "none" | "unclear" | null;
  assurance_standard?: string | null;
}

export interface Indicator {
  indicator_id: string;
  label: string;
  pillar: "E" | "S" | "G" | "X" | "D" | "W";
  unit_default?: string | null;
  value_type: "numeric" | "boolean" | "text" | "categorical";
  gri?: string[] | null;
  ojk_pojk51?: string[] | null;
  ojk_pspk?: string[] | null;
  sasb?: string[] | null;
  tcfd?: string[] | null;
  issb?: string[] | null;
  definition?: string | null;
  sort_order: number;
}

export interface Observation {
  obs_id: string;
  ticker: string;
  indicator_id: string;
  period_fy: number;
  value_num?: number | null;
  value_text?: string | null;
  value_bool?: boolean | null;
  unit?: string | null;
  scope_note?: string | null;
  doc_id: string;
  page: number;
  quote: string;
  quote_verified: boolean;
  extraction_method: "manual" | "rule" | "llm" | "partner";
  extraction_model?: string | null;
  confidence?: number | null;
  source_org: string;
  as_of: string;
  is_sample: boolean;
}

export interface Assessment {
  assessment_id: string;
  ticker: string;
  period_fy: number;
  methodology_version: string;
  layer: Layer;
  tier?: Tier | null;
  score?: number | null;
  rationale?: string | null;
  status: "draft" | "reviewed" | "published" | "withdrawn";
  published_at?: string | null;
}

export interface MethodologyVersion {
  version: string;
  effective_from: string;
  summary: string;
}

export interface Financial {
  ticker: string; fiscal_year: number; item: string; value: number | null; currency: string | null;
  period_end: string | null; source: string; source_symbol: string | null; source_label: string | null; retrieved_at: string; statement: string | null;
}

export interface DataProvider {
  listFinancials(ticker: string): Promise<Financial[]>;
  listIssuers(): Promise<Issuer[]>;
  getIssuer(ticker: string): Promise<Issuer | null>;
  listDocuments(ticker?: string): Promise<Document[]>;
  listIndicators(): Promise<Indicator[]>;
  listObservations(ticker: string): Promise<Observation[]>;
  listAssessments(ticker: string): Promise<Assessment[]>;
  listMethodologyVersions(): Promise<MethodologyVersion[]>;
  stats(): Promise<{
    issuers_covered: number;
    issuers_in_progress: number;
    universe: number;
    documents: number;
    pages: number;
    observations: number;
    observations_verified: number;
    sample_mode: boolean;
  }>;
}
