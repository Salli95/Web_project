import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

const ALLOWED_SERVER_KEYS = new Set(["API_URL", "FRONTEND_ORIGIN", "MAX_VIDEO_MB"]);

function loadRootEnv(): Record<string, string> {
  const rootEnvPath = path.resolve(process.cwd(), "..", ".env");
  const publicEnv: Record<string, string> = {};

  if (!fs.existsSync(rootEnvPath)) {
    return publicEnv;
  }

  const content = fs.readFileSync(rootEnvPath, "utf8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;

    const eqIndex = line.indexOf("=");
    if (eqIndex <= 0) continue;

    const key = line.slice(0, eqIndex).trim();
    let value = line.slice(eqIndex + 1).trim();

    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }

    // Only allowlist frontend-relevant keys; never load API secrets into Next.js.
    if (key === "NEXT_PUBLIC_API_URL" || key === "NEXT_PUBLIC_WS_URL") {
      const resolved = process.env[key] ?? value;
      process.env[key] = resolved;
      publicEnv[key] = resolved;
    } else if (ALLOWED_SERVER_KEYS.has(key) && process.env[key] === undefined) {
      process.env[key] = value;
    }
  }

  return publicEnv;
}

const publicEnv = loadRootEnv();

const nextConfig: NextConfig = {
  output: "standalone",
  env: publicEnv,
  poweredByHeader: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ...(process.env.NODE_ENV === "production"
          ? [{ key: "Strict-Transport-Security", value: "max-age=31536000" }] : []),
      ],
    }];
  },
};

export default nextConfig;
