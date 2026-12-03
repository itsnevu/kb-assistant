import type { NextConfig } from "next";

// API Python (FastAPI, kb-assistant/api.py). Bisa diganti lewat env KB_API_URL.
const API = process.env.KB_API_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  output: "standalone", // untuk Docker/VPS
  cacheComponents: true,
  // indikator dev Next.js di kanan bawah agar tidak menutupi footer sidebar
  devIndicators: { position: "bottom-right" },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/kb/:path*", destination: `${API}/:path*` }];
  },
};

export default nextConfig;
