import type { OptimizationMode, OptimizeResponse, PlatformId } from "@uni/shared";

/** Messages between content script / extension pages and the background worker. */
export type BgRequest =
  | { type: "optimize"; prompt: string; platform: PlatformId; mode?: OptimizationMode }
  | { type: "auth:state" }
  | { type: "auth:pair"; code: string }
  | { type: "auth:logout" }
  | { type: "panel:open" };

export type BgResponse<T = unknown> = { ok: true; data: T } | { ok: false; error: { code: string; message: string } };

export interface AuthState {
  signedIn: boolean;
  email: string | null;
  apiBaseUrl: string;
}

export type OptimizeResult = OptimizeResponse;

/** Messages from extension pages (side panel) to the content script in the active tab. */
export type TabRequest = { type: "page:getPrompt" } | { type: "page:setPrompt"; text: string } | { type: "page:info" };

export interface PageInfo {
  platform: PlatformId | null;
  hasInput: boolean;
}

export function sendToBackground<T>(msg: BgRequest): Promise<BgResponse<T>> {
  return chrome.runtime.sendMessage(msg).catch((err: unknown) => ({
    ok: false as const,
    error: { code: "extension_error", message: err instanceof Error ? err.message : "Extension error" },
  }));
}
