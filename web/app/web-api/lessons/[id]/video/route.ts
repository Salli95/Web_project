import { type NextRequest } from "next/server";
import { API_URL, ApiError } from "@/lib/api";
import { currentUser } from "@/lib/dal";
import { readToken } from "@/lib/session";

type Context = { params: Promise<{id: string}> };

function error(status: number) {
  const title = new ApiError(status).message;
  const type = status === 422 ? "https://example.com/problems/validation-error" : "about:blank";
  const errors = status === 422 ? [{ field: "body", message: "Выберите видеофайл." }] : undefined;
  return Response.json({ type, status, title, errors }, {
    status, headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" },
  });
}

function matchesOrigin(req: NextRequest) {
  const origin = req.headers.get("origin");
  if (!origin || origin === "null") return false;
  const configured = process.env.FRONTEND_ORIGIN?.split(",").map(s => s.trim().replace(/\/$/, ""));
  if (configured?.length) return configured.includes(origin);
  // Standalone Next listens on an internal hostname behind the ingress.
  const host = req.headers.get("host");
  const protocol = req.headers.get("x-forwarded-proto")?.split(",")[0].trim() || req.nextUrl.protocol.slice(0,-1);
  return !!host && ["http","https"].includes(protocol) && origin === protocol + "://" + host;
}

async function stream(req: NextRequest, { params }: Context) {
  const upload = req.method === "PUT";
  if (upload && !matchesOrigin(req)) return error(403);
  const token = await readToken();
  if (!token) return error(401);
  const { id } = await params;
  if (!/^[1-9][0-9]*$/.test(id)) return error(404);
  try {
    const user = await currentUser();
    if (!user) return error(401);
    if (upload && user.role !== "admin") return error(403);

    const headers = new Headers({ Authorization: "Bearer " + token, "Accept-Encoding": "identity" });
    const init: RequestInit & { duplex?: "half" } = {
      method: req.method, headers, cache: "no-store", redirect: "error", signal: req.signal,
    };
    if (upload) {
      if (!req.body) return error(422);
      headers.set("Content-Type", req.headers.get("content-type") || "application/octet-stream");
      init.body = req.body;
      init.duplex = "half";
    } else {
      const range = req.headers.get("range");
      if (range) headers.set("Range",range);
    }
    const res = await fetch(API_URL + "/lessons/" + id + "/video", init);
    const out = new Headers({ "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff" });
    for (const key of ["Content-Type","Content-Length","Accept-Ranges","Content-Range","Retry-After","ETag","Last-Modified"]) {
      const value = res.headers.get(key);
      if (value) out.set(key,value);
    }
    return new Response(res.body, { status: res.status, headers: out });
  } catch (e) {
    return error(e instanceof ApiError ? e.status : 503);
  }
}

export const GET = stream;
export const PUT = stream;
