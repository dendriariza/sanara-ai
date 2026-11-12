import type {
  Assessment, DataProvider, Document, Indicator, Issuer, MethodologyVersion, Observation,
} from "../types";
import issuers from "@/data/seed/issuers.json";
import documents from "@/data/seed/documents.json";
import indicators from "@/data/seed/indicators.json";
import observations from "@/data/seed/observations.json";
import assessments from "@/data/seed/assessments.json";
import methodology from "@/data/seed/methodology_versions.json";

const I = issuers as Issuer[];
const D = documents as Document[];
const N = indicators as Indicator[];
const O = observations as Observation[];
const A = assessments as Assessment[];
const M = methodology as MethodologyVersion[];

export function seedProvider(): DataProvider {
  return {
    async listFinancials() {
      return [];
    },
    async listIssuers() {
      return [...I].sort((a, b) => a.ticker.localeCompare(b.ticker));
    },
    async getIssuer(ticker) {
      return I.find((x) => x.ticker === ticker) ?? null;
    },
    async listDocuments(ticker) {
      return D.filter((d) => !ticker || d.ticker === ticker).sort(
        (a, b) => b.fiscal_year - a.fiscal_year || a.doc_type.localeCompare(b.doc_type),
      );
    },
    async listIndicators() {
      return [...N].sort((a, b) => a.sort_order - b.sort_order);
    },
    async listObservations(ticker) {
      return O.filter((o) => o.ticker === ticker);
    },
    async listAssessments(ticker) {
      return A.filter((a) => a.ticker === ticker);
    },
    async listMethodologyVersions() {
      return M;
    },
    async stats() {
      const pages = D.reduce((s, d) => s + (d.page_count ?? 0), 0);
      return {
        issuers_covered: I.filter((x) => x.coverage_status === "covered").length,
        issuers_in_progress: I.filter((x) => x.coverage_status === "in_progress").length,
        universe: I.length,
        documents: D.length,
        pages,
        observations: O.filter((o) => !o.is_sample).length,
        observations_verified: O.filter((o) => !o.is_sample && o.quote_verified).length,
        sample_mode: O.some((o) => o.is_sample),
      };
    },
  };
}
