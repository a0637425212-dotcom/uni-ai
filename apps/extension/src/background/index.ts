import { createUniClient, UniApiError, type OptimizeResponse } from "@uni/shared";
import type { AuthState, BgRequest, BgResponse } from "../shared/messages";
import {
  API_BASE_URLS,
  addHistory,
  getSession,
  getSettings,
  setSession,
  type Session,
} from "../shared/storage";

/**
 * Background service worker: the only place that talks to the UNI API and the
 * only place that touches tokens. Content scripts never see credentials.
 */

interface TokenResponse {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  user: { email: string };
}

let refreshing: Promise<Session | null> | null = null;

async function baseUrl(): Promise<string> {
  return API_BASE_URLS[(await getSettings()).apiTarget];
}

function toSession(t: TokenResponse): Session {
  return {
    accessToken: t.access_token,
    accessExpiresAt: Date.now() + t.expires_in * 1000,
    refreshToken: t.refresh_token,
    email: t.user.email,
  };
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const base = await baseUrl();
  const res = await fetch(`${base}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).catch(() => {
    throw new UniApiError(0, "network_error", `Can't reach the UNI API at ${base}. Check it is running, or pick another API in Settings.`);
  });
  const json = (await res.json().catch(() => null)) as { error?: { code: string; message: string } } | null;
  if (!res.ok) throw new UniApiError(res.status, json?.error?.code ?? "http_error", json?.error?.message ?? `HTTP ${res.status}`);
  return json as T;
}

/** Single-flight refresh: refresh tokens rotate, so two parallel refreshes would log the user out. */
async function refreshSession(current: Session): Promise<Session | null> {
  refreshing ??= (async () => {
    try {
      const next = toSession(await postJson<TokenResponse>("/v1/auth/refresh", { refresh_token: current.refreshToken }));
      await setSession(next);
      return next;
    } catch (err) {
      if (err instanceof UniApiError && err.status === 401) await setSession(null);
      return null;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

async function accessToken(): Promise<string | null> {
  const session = await getSession();
  if (!session) return null;
  if (session.accessExpiresAt - Date.now() > 30_000) return session.accessToken;
  return (await refreshSession(session))?.accessToken ?? null;
}

async function client() {
  return createUniClient({ baseUrl: await baseUrl(), getAccessToken: accessToken });
}

async function handle(msg: BgRequest, sender: chrome.runtime.MessageSender): Promise<unknown> {
  switch (msg.type) {
    case "optimize": {
      const settings = await getSettings();
      const input = {
        prompt: msg.prompt,
        platform: msg.platform,
        mode: msg.mode ?? settings.mode,
        save_to_history: settings.saveToAccountHistory,
      };
      let result: OptimizeResponse;
      try {
        result = await (await client()).optimize(input);
      } catch (err) {
        // Access token rejected (e.g. revoked device): try one refresh, then retry once.
        const session = await getSession();
        if (err instanceof UniApiError && err.status === 401 && session && (await refreshSession(session))) {
          result = await (await client()).optimize(input);
        } else throw err;
      }
      if (settings.keepLocalHistory) {
        await addHistory({
          id: result.id,
          platform: msg.platform,
          original: result.original,
          optimized: result.optimized,
          skills: result.skills.filter((s) => s.category !== "core").map((s) => s.name),
          createdAt: Date.now(),
          favorite: false,
        });
      }
      return result;
    }
    case "auth:state": {
      const session = await getSession();
      return { signedIn: !!session, email: session?.email ?? null, apiBaseUrl: await baseUrl() } satisfies AuthState;
    }
    case "auth:pair": {
      const code = msg.code.trim().toUpperCase();
      if (!/^[A-Z2-9]{4}-?[A-Z2-9]{4}$/.test(code)) {
        throw new UniApiError(400, "invalid_code", "Enter the 8-character code from your dashboard.");
      }
      const normalized = code.includes("-") ? code : `${code.slice(0, 4)}-${code.slice(4)}`;
      const t = await postJson<TokenResponse>("/v1/auth/pair", { code: normalized, device_name: "Chrome extension" });
      await setSession(toSession(t));
      return { signedIn: true, email: t.user.email, apiBaseUrl: await baseUrl() } satisfies AuthState;
    }
    case "auth:logout": {
      const token = await accessToken();
      if (token) {
        await fetch(`${await baseUrl()}/v1/auth/logout`, { method: "POST", headers: { Authorization: `Bearer ${token}` } }).catch(
          () => undefined,
        );
      }
      await setSession(null);
      return { signedIn: false, email: null, apiBaseUrl: await baseUrl() } satisfies AuthState;
    }
    case "panel:open": {
      const windowId = sender.tab?.windowId;
      if (windowId !== undefined) await chrome.sidePanel.open({ windowId });
      return null;
    }
  }
}

chrome.runtime.onMessage.addListener((msg: BgRequest, sender, sendResponse: (r: BgResponse) => void) => {
  // Only accept messages from this extension's own pages and content scripts.
  if (sender.id !== chrome.runtime.id) return false;
  handle(msg, sender)
    .then((data) => sendResponse({ ok: true, data }))
    .catch((err: unknown) => {
      const e = err instanceof UniApiError ? err : new UniApiError(0, "extension_error", "Something went wrong.");
      sendResponse({ ok: false, error: { code: e.code, message: e.message } });
    });
  return true; // async response
});
