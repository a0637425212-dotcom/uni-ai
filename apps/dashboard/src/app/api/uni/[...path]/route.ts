import { NextResponse } from "next/server";
import { API_URL, clearSession, readTokens, refreshTokens, sameOrigin, writeSession } from "@/lib/server/session";

/**
 * Same-origin proxy to the UNI API: /api/uni/<path> -> {API}/v1/<path>.
 * Adds the bearer token from the httpOnly cookie, refreshes it once on 401,
 * and only forwards paths on the allowlist (token-issuing endpoints go through
 * /api/auth/* instead so tokens never reach the browser).
 */

const ALLOW = [
  /^me(\/.*)?$/,
  /^auth\/me$/,
  /^auth\/(verify-email|resend-verification)$/,
  /^auth\/password\/(forgot|reset)$/,
  /^devices(\/[\w-]+)?$/,
  /^devices\/pair-code$/,
  /^skills$/,
  /^optimize$/,
];

const MAX_BODY = 256 * 1024;

async function handle(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const joined = path.join("/");
  if (!ALLOW.some((r) => r.test(joined))) {
    return NextResponse.json({ error: { code: "not_found", message: "Not found." } }, { status: 404 });
  }
  if (req.method !== "GET" && !sameOrigin(req)) {
    return NextResponse.json({ error: { code: "bad_origin", message: "Request blocked." } }, { status: 403 });
  }

  const body = req.method === "GET" || req.method === "HEAD" ? undefined : await req.text();
  if (body && body.length > MAX_BODY) {
    return NextResponse.json({ error: { code: "payload_too_large", message: "Request too large." } }, { status: 413 });
  }
  const url = `${API_URL}/v1/${joined}${new URL(req.url).search}`;
  const { access, refresh } = await readTokens();

  const call = (token: string | null) =>
    fetch(url, {
      method: req.method,
      headers: {
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body,
      cache: "no-store",
    });

  let upstream: Response;
  let rotated: Awaited<ReturnType<typeof refreshTokens>> = null;
  try {
    upstream = await call(access);
    if (upstream.status === 401 && refresh) {
      rotated = await refreshTokens(refresh);
      if (rotated) upstream = await call(rotated.access_token);
    } else if (!access && refresh) {
      // Access cookie expired but we still have a refresh token: rotate and retry.
      rotated = await refreshTokens(refresh);
      if (rotated) upstream = await call(rotated.access_token);
    }
  } catch {
    return NextResponse.json({ error: { code: "api_unreachable", message: "Can't reach the UNI API." } }, { status: 502 });
  }

  const contentType = upstream.headers.get("content-type") ?? "application/json";
  const res = new NextResponse(upstream.status === 204 ? null : await upstream.arrayBuffer(), {
    status: upstream.status,
    headers: { "Content-Type": contentType, "Cache-Control": "no-store" },
  });
  const disposition = upstream.headers.get("content-disposition");
  if (disposition) res.headers.set("Content-Disposition", disposition);
  if (rotated) writeSession(res, rotated);
  else if (upstream.status === 401 && (access || refresh)) clearSession(res);
  return res;
}

export const GET = handle;
export const POST = handle;
export const PATCH = handle;
export const PUT = handle;
export const DELETE = handle;
