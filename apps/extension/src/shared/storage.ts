import { normalizeMode, type OptimizationMode, type PlatformId } from "@uni/shared";

/**
 * Everything the extension persists lives in chrome.storage.local on this device.
 * Nothing here is synced to the UNI account unless the user turns on history sync
 * in the dashboard (and asks to save a given prompt).
 */

export const API_BASE_URLS = {
  local: "http://localhost:8000",
  production: "https://api.uni-ai.site",
} as const;
export type ApiTarget = keyof typeof API_BASE_URLS;

export interface Settings {
  apiTarget: ApiTarget;
  mode: OptimizationMode;
  /** User has agreed that UNI may read the prompt box when they click the UNI button. */
  consentReadPrompt: boolean;
  showInlineButton: boolean;
  keepLocalHistory: boolean;
  /** Ask the API to save optimizations to the account history (requires sync enabled in the dashboard). */
  saveToAccountHistory: boolean;
}

export const DEFAULT_SETTINGS: Settings = {
  // No production API is deployed yet, so every build talks to the local API unless the build opts in with
  // VITE_UNI_API_TARGET=production (the store build, once the API is live). Changeable in Settings → API.
  apiTarget: import.meta.env.VITE_UNI_API_TARGET === "production" ? "production" : "local",
  mode: "auto",
  consentReadPrompt: false,
  showInlineButton: true,
  keepLocalHistory: true,
  saveToAccountHistory: false,
};

export interface Session {
  accessToken: string;
  accessExpiresAt: number; // epoch ms
  refreshToken: string;
  email: string;
}

export interface LocalHistoryItem {
  id: string;
  platform: PlatformId;
  original: string;
  optimized: string;
  skills: string[];
  createdAt: number;
  favorite: boolean;
}

const MAX_LOCAL_HISTORY = 50;

export async function getSettings(): Promise<Settings> {
  const { settings } = await chrome.storage.local.get("settings");
  const merged = { ...DEFAULT_SETTINGS, ...(settings as Partial<Settings> | undefined) };
  return { ...merged, mode: normalizeMode(merged.mode) }; // older versions stored "professional" / "advanced"
}

/** Stores only what the user changed, so a later change to a default (like the API target) still applies. */
export async function updateSettings(patch: Partial<Settings>): Promise<Settings> {
  const { settings } = await chrome.storage.local.get("settings");
  const stored = { ...(settings as Partial<Settings> | undefined), ...patch };
  await chrome.storage.local.set({ settings: stored });
  return getSettings();
}

export async function getSession(): Promise<Session | null> {
  const { session } = await chrome.storage.local.get("session");
  return (session as Session | undefined) ?? null;
}

export async function setSession(session: Session | null): Promise<void> {
  if (session) await chrome.storage.local.set({ session });
  else await chrome.storage.local.remove("session");
}

export async function getHistory(): Promise<LocalHistoryItem[]> {
  const { history } = await chrome.storage.local.get("history");
  return (history as LocalHistoryItem[] | undefined) ?? [];
}

export async function addHistory(item: LocalHistoryItem): Promise<void> {
  const items = await getHistory();
  // Keep favorites, trim the rest to the newest MAX_LOCAL_HISTORY entries.
  const next = [item, ...items];
  const favorites = next.filter((i) => i.favorite);
  const rest = next.filter((i) => !i.favorite).slice(0, MAX_LOCAL_HISTORY);
  await chrome.storage.local.set({ history: [...favorites, ...rest].sort((a, b) => b.createdAt - a.createdAt) });
}

export async function toggleFavorite(id: string): Promise<void> {
  const items = await getHistory();
  await chrome.storage.local.set({ history: items.map((i) => (i.id === id ? { ...i, favorite: !i.favorite } : i)) });
}

export async function clearHistory(): Promise<void> {
  await chrome.storage.local.remove("history");
}
