import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";

const nextConfig: NextConfig = {
  // Isolate development cache from production builds to eliminate concurrent build collisions
  distDir: process.env.NEXT_DIST_DIR || (isDev ? ".next-dev" : ".next"),
  reactStrictMode: true,
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
    ],
  },
};

export default nextConfig;

