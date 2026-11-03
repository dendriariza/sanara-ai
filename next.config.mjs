import path from "node:path";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const isStatic = process.env.STATIC_EXPORT === "1";

const nextConfig = {
  reactStrictMode: true,
  // Demo / static mode: `npm run demo:build` emits ./out with the seed data baked in.
  // Production on Vercel: leave STATIC_EXPORT unset; pages render from Supabase at request time.
  ...(isStatic ? { output: "export", trailingSlash: true } : {}),
  images: { unoptimized: true },
  webpack: (config) => {
    config.resolve.alias["@"] = __dirname;
    return config;
  },
};

export default nextConfig;
