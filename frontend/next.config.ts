import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  experimental: { proxyClientMaxBodySize: "22mb" },
  poweredByHeader: false,
  async rewrites() {
    const port = process.env.PEERLENS_TEST === "1" ? 8100 : 8000;
    return {
      beforeFiles: [
        {
          source: "/api/v1/:path*",
          destination: `http://127.0.0.1:${port}/api/v1/:path*`,
        },
      ],
    };
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};
export default config;
