import path from "node:path";
import { fileURLToPath } from "node:url";
const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const isStatic = process.env.STATIC_EXPORT === "1";

const nextConfig = {
  reactStrictMode: true,
  // Pages use ISR (revalidate = 300). For a fully static demo build from seed data,
  // set STATIC_EXPORT=1 (note: ISR is ignored under static export).
  ...(isStatic ? { output: "export", trailingSlash: true } : { trailingSlash: true }),
  images: { unoptimized: true },
  webpack: (config) => {
    config.resolve.alias["@"] = __dirname;
    return config;
  },
};

export default nextConfig;
