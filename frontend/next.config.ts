import type { NextConfig } from "next";

const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  images: {
    unoptimized: true,
  },
  async rewrites() {
    // On Vercel Services deployments, top-level vercel.json routes /api/* straight to the FastAPI backend service.
    if (process.env.VERCEL) {
      return [];
    }
    return [
      {
        source: "/api/health",
        destination: `${BACKEND_URL}/health`,
      },
      {
        source: "/api/v1/:path*",
        destination: `${BACKEND_URL}/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
