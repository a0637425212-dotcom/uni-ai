import "server-only";
import { cookies } from "next/headers";
import type { NextResponse } from "next/server";

/**
 * Backend-for-frontend session. The browser never sees an API token: the access
 * and refresh tokens live in httpOnly, SameSite=Lax cookies scoped to this app,
 * and every API call goes through /api/uni/* on this server.
 */

export const API_URL = (process.env.UNI_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
export const APP_ORIGIN = (process.env.UNI_APP_URL ?? "http://localhost:3001").replace(/\/$/, "");

export const ACCESS_COOKIE = "uni_at";
export const REFRESH_COOKIE = "uni_rt";

const secure = APP_ORIGIN.startsWith("https://");
const REFRESH_MAX_AGE = 60 * 60 * 24 * 30;

export interface TokenResponse {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  device_id: string;
  user: { id: string; email: string; email_verified: boolean; plan: string };
}

export function writeSession(res: NextResponse, t: TokenResponse) {
  res.cookies.set(ACCESS_COOKIE, t.access_token, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: Math.max(30, t.expires_in - 15),
  });
  res.cookies.set(REFRESH_COOKIE, t.refresh_token, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: REFRESH_MAX_AGE,
  });
}

export function clearSession(res: NextResponse) {
  res.cookies.set(ACCESS_COOKIE, "", { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge: 0 });
  res.cookies.set(REFRESH_COOKIE, "", { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge: 0 });
}

export async function readTokens() {
  const jar = await cookies();
  return { access: jar.get(ACCESS_COOKIE)?.value ?? null, refresh: jar.get(REFRESH_COOKIE)?.value ?? null };
}

/** Rotate the refresh token. Returns null if the API rejects it (revoked or expired). */
export async function refreshTokens(refresh: string): Promise<TokenResponse | null> {
  const res = await fetch(`${API_URL}/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
    cache: "no-store",
  }).catch(() => null);
  if (!res?.ok) return null;
  return (await res.json()) as TokenResponse;
}

/**
 * CSRF defence for state-changing requests: cookies are SameSite=Lax, and on top
 * of that the Origin (or, failing that, Referer) must be this app.
 */
export function sameOrigin(req: Request): boolean {
  const origin = req.headers.get("origin");
  if (origin) return origin === APP_ORIGIN || origin === new URL(req.url).origin;
  const referer = req.headers.get("referer");
  if (!referer) return false;
  try {
    const o = new URL(referer).origin;
    return o === APP_ORIGIN || o === new URL(req.url).origin;
  } catch {
    return false;
  }
}
