import type { NextConfig } from "next";

// The Python API (api/main.py). `npm run dev` starts it on 8765 next to `next dev`.
const API_URL = (process.env.ASTRAI_API_URL || "http://127.0.0.1:8765").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  // The browser reaches the API through this proxy, so it never needs its own address.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
