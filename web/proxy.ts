import { NextRequest, NextResponse } from "next/server";
import { loginUrl } from "./lib/courses";
import { socketUrl } from "./lib/socket";

export function proxy(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  const protocol = req.headers.get("x-forwarded-proto")?.split(",")[0].trim() === "https" ? "https:" : req.nextUrl.protocol;
  const origin = new URL(protocol + "//" + (req.headers.get("host") || req.nextUrl.host)).origin;
  const protectedPage = /^\/(my-courses|admin|account|assistant|favorites)(\/|$)|^\/courses\/[^/]+\/lessons\//.test(pathname);
  if (req.method === "GET" && protectedPage && !req.cookies.has("session")) {
    return NextResponse.redirect(new URL(loginUrl(pathname + search, req.cookies.has("had-session")), origin));
  }
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const dev = process.env.NODE_ENV === "development";
  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "connect-src 'self' " + new URL(socketUrl(origin)).origin + (dev ? " ws://localhost:*" : ""),
    "media-src 'self'", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'", "form-action 'self'",
  ].join("; ");
  const headers = new Headers(req.headers);
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", policy);
  const res = NextResponse.next({ request: { headers } });
  res.headers.set("Content-Security-Policy", policy);
  return res;
}

// Do not buffer large video PUTs in Proxy. Their handler checks Origin and role itself.
export const config = { matcher: ["/((?!web-api/|_next/static|_next/image|favicon.ico|icon.svg).*)"] };
