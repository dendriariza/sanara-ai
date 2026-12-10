import file from "@/lib/satellite.json";

/** Land opened and land turned green at each mine, measured from Sentinel-2 (pipeline/satellite_land.py). Outside estimate. */
export type SatYear = { scenes: number; bareHa?: number; vegetatedHa?: number; clearShare?: number; newlyBareHa?: number; newlyGreenHa?: number; comparedHa?: number };
export type SatSite = {
  ticker: string; mines: { id: string; name: string; share: number; productionMt: number | null }[]; areaHa: number; outline: string; fallback: boolean; masked?: boolean; palmHa?: number | null; sharedHa?: number; crowded?: number; grownHa?: number;
  years: Record<string, SatYear>; latest: { date: string; clear: number } | string | null; reading: string; images: { years: number[]; change: string | null };
};
export const SAT = file as unknown as { credit: string; method: { res: number; bare: number; veg: number; minObs: number; season: string; imagery: string }; sites: Record<string, SatSite> };
export const satFor = (t: string) => Object.entries(SAT.sites ?? {}).filter(([, s]) => s.ticker === t.toUpperCase()).sort((a, b) => b[1].areaHa - a[1].areaHa);
export const SAT_SRC = [
  { label: "Copernicus Sentinel-2 L2A via Microsoft Planetary Computer (contains modified Copernicus Sentinel data)", url: "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a" },
  { label: "Mine outlines: Tang and Werner (2023), global mining footprint, Zenodo 7894216, CC BY 4.0", url: "https://zenodo.org/records/7894216" },
];

import forest from "@/lib/forest_loss.json";
import gemFile from "@/lib/wgj/gem.json";
/** Tree cover lost inside each outline (Hansen Global Forest Change v1.13). */
export const FOREST = forest as unknown as { credit: string; sites: Record<string, { forest2000Ha: number; loss2021to2025Ha: number; lossHa: Record<string, number> }> };
export const CROWDED = 0.25;
/** Share of a company's operating GEM output at isolated measured sites (same rule as pipeline/checks_build.py). */
export function isolatedShare(t: string, sites: SatSite[]) {
  const ops = ((gemFile as unknown as { companies: Record<string, { mines: { id: string; status: string; production: number | null }[] }> }).companies[t.toUpperCase()]?.mines ?? []).filter((m) => m.status === "Operating");
  const tot = ops.reduce((a, m) => a + (m.production ?? 0), 0);
  const iso = new Set(sites.filter((s) => (s.crowded ?? 0) < CROWDED).flatMap((s) => s.mines.map((m) => m.id)));
  return tot ? ops.filter((m) => iso.has(m.id)).reduce((a, m) => a + (m.production ?? 0), 0) / tot : 0;
}
