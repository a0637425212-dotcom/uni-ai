import { NextResponse } from "next/server";
import { API_URL, clearSession, readTokens, sameOrigin, writeSession, type TokenResponse } from "@/lib/server/session";

/**
 * POST /api/auth/login | signup | logout
 * Login and signup exchange credentials for tokens and store them in httpOnly
 * cookies; the response body carries only the user, never a token.
 */

function error(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

export async function POST(req: Request, ctx: { params: Promise<{ action: string }> }) {
  const { action } = await ctx.params;
  if (!sameOrigin(req)) return error(403, "bad_origin", "Request blocked.");

  if (action === "logout") {
    const { access } = await readTokens();
    if (access) {
      await fetch(`${API_URL}/v1/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${access}` },
        cache: "no-store",
      }).catch(() => undefined);
    }
    const res = NextResponse.json({ ok: true });
    clearSession(res);
    return res;
  }

  if (action !== "login" && action !== "signup") return error(404, "not_found", "Not found.");

  const body = (await req.json().catch(() => null)) as { email?: unknown; password?: unknown } | null;
  if (!body || typeof body.email !== "string" || typeof body.password !== "string") {
    return error(422, "invalid_request", "Enter your email and password.");
  }

  const upstream = await fetch(`${API_URL}/v1/auth/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: body.email, password: body.password, device_name: "Web dashboard" }),
    cache: "no-store",
  }).catch(() => null);

  if (!upstream) return error(502, "api_unreachable", "Can't reach the UNI API. Is it running?");
  const json = (await upstream.json().catch(() => null)) as (TokenResponse & { error?: unknown }) | null;
  if (!upstream.ok || !json) {
    return NextResponse.json(json ?? { error: { code: "http_error", message: "Something went wrong." } }, { status: upstream.status });
  }
  const res = NextResponse.json({ user: json.user }, { status: upstream.status });
  writeSession(res, json);
  return res;
}
