import type { NextConfig } from "next";

const config: NextConfig = {
  // Yerelde Python API ayrı çalışır; Vercel'de aynı alan adındaki api/index.py'ye gider.
  rewrites: async () => [
    {
      source: "/api/py/:path*",
      destination:
        process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000/api/py/:path*" : "/api/index",
    },
  ],
};

export default config;
