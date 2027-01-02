import type { NextConfig } from "next";
const apiBaseUrl = (process.env.API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const nextConfig: NextConfig = {
  async headers() {
    return [{ source: "/:path*", headers: [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "X-Frame-Options", value: "DENY" },
    ] }];
  },
  async rewrites() {
    return [
      { source: "/api/meta", destination: `${apiBaseUrl}/meta` },
      { source: "/api/stats/query", destination: `${apiBaseUrl}/stats/query` },
      { source: "/api/players/:path*", destination: `${apiBaseUrl}/players/:path*` },
    ];
  },
};
export default nextConfig;
