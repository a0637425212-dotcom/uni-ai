import type { PageInfo, TabRequest } from "./messages";

/** Talk to the content script in the active tab (side panel / popup only). */
export async function activeTabId(): Promise<number | null> {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tab?.id ?? null;
}

export async function sendToTab<T>(msg: TabRequest): Promise<T | null> {
  const id = await activeTabId();
  if (id === null) return null;
  // Rejects when no UNI content script runs in that tab (unsupported site).
  return (chrome.tabs.sendMessage(id, msg) as Promise<T>).catch(() => null);
}

export function pageInfo(): Promise<PageInfo | null> {
  return sendToTab<PageInfo>({ type: "page:info" });
}
