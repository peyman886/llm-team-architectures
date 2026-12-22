import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Everything is read from the repository at build time, so the result is a folder of plain files.
  output: "export",
  trailingSlash: true,
};

export default nextConfig;
