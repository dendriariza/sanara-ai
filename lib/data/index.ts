import type { DataProvider } from "../types";
import { seedProvider } from "./seed";

let cached: DataProvider | null = null;

export function getData(): DataProvider {
  if (cached) return cached;
  const which = process.env.DATA_PROVIDER ?? "seed";
  if (which === "supabase") {
    // Lazy require so the seed build never needs Supabase env vars.
    const { supabaseProvider } = require("./supabase") as typeof import("./supabase");
    cached = supabaseProvider();
  } else {
    cached = seedProvider();
  }
  return cached;
}
