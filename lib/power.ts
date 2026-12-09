import file from "@/lib/power.json";
import type { Chart } from "@/components/AnalysisCharts";

/** Global Energy Monitor power data for Indonesia (built by pipeline/gem_power_build.py). Outside data, CC BY 4.0. */
type Stage = { operating: number; pipeline: number };
export type Deal = { plant: string; year: number | null; type: string; usd: number | null; captive: string | null; plantStatus: string; owner: string; parent: string };
export const POWER = file as unknown as {
  source: Record<string, string>;
  companies: Record<string, { fuels: Record<string, Record<string, { gross: number; equity: number; unknownShare: number }>>; captiveCoal: { plant: string; unit: string; mw: number; status: string; captive: string; share: number | null; province: string }[]; units: number; entityFound: boolean }>;
  national: { byFuel: Record<string, Stage>; coalByGroup: Record<string, Stage>; coalCaptive: Record<"operating" | "pipeline", { captive: number; grid: number }>; captiveByIndustry: Record<string, Stage>; coalAge: Record<string, number>; plannedRetirement: { plant: string; unit: string; mw: number; year: number; owners: string }[] };
  owners: { name: string; hq: string | null; operating: number; pipeline: number; plants: number }[];
  finance: { byCountry: { country: string; plants: number; deals: number; since2021: number }[]; banks: { name: string; type: string; plants: number; dealCount: number; knownUsd: number; unknownAmount: number; since2021: number; captive: number; deals: Deal[] }[]; deals: number; unknownFinancier: number };
};
export const GEM_SRC = [{ label: "Global Energy Monitor, Global Integrated Power Tracker (Sept 2026), Global Coal Plant Tracker (July 2026), CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-integrated-power-tracker/" }];
export const FIN_SRC = [{ label: "Global Energy Monitor, Global Coal Project Finance Tracker (Aug 2026), CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-coal-project-finance-tracker/" }];

/** A chart card in the same shape the Analysis charts use; outside data carries the "Outside estimate" badge. */
export function chart(id: string, title: string, kind: string, unit: string, x: string[], series: { key: string; label: string; values: (number | null)[] }[], method: string, sources = GEM_SRC, reading?: string, caveat?: string): Chart {
  return { id, title, kind, unit, x, series: series.map((s, i) => ({ ...s, slot: i + 1 })), method, sources, badge: "Outside estimate", lenses: { all: { reading } }, caveat: caveat ?? null };
}
export const mw = (v: number) => `${Math.round(v).toLocaleString("en-US")} MW`;
