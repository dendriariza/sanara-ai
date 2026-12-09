import file from "@/lib/transition.json";

/** The transition ladder (built by pipeline/transition_build.py): per company, seven stages, each with the datapoints that
 *  show it. A stage's status counts only what the company's own report gives; outside sources are shown beside, never counted. */
export type TxItem = { id: string; name: string; source: "report" | "outside" | "derived"; disclosed: boolean; value?: string | null; year?: number; ref?: string | null; held?: string; checked?: boolean; series?: { year: number; value: string }[] | null };
export type TxStage = { key: string; disclosed: number; of: number; status: "evidence" | "partial" | "none"; items: TxItem[] };
export const TX = file as unknown as { stages: { key: string; name: string; question: string }[]; companies: Record<string, { name: string; kind?: "coal" | "utility"; stages: TxStage[] }> };
export const STATUS: Record<TxStage["status"], string> = { evidence: "Mostly disclosed", partial: "Partly disclosed", none: "Not disclosed" };
export const txFor = (ticker: string) => TX.companies[ticker.toUpperCase()];
