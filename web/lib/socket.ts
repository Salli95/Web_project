// Local Compose exposes FastAPI on port 8000. Traefik routes /api to it in production.
export function socketUrl(origin: string) {
  const explicit = process.env.NEXT_PUBLIC_WS_URL;
  const host = new URL(origin);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(host.hostname);
  const base = new URL(process.env.NEXT_PUBLIC_API_URL || (local ? "http://localhost:8000" : "/api"), origin);
  const localApi = ["localhost", "127.0.0.1", "[::1]"].includes(base.hostname);
  const url = explicit ? new URL(explicit, origin) : localApi && !local ? new URL("/api", origin) : base;
  if (!explicit) url.pathname = url.pathname.replace(/\/$/, "") + "/ws";
  url.protocol = ["https:", "wss:"].includes(url.protocol) ? "wss:" : "ws:";
  return url.toString();
}
