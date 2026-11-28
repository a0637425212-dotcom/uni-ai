import { findComposer } from "./detect";
import { readText, writeText } from "./dom";
import type { PlatformAdapter } from "./types";

export type { PlatformAdapter } from "./types";

/**
 * Known selectors, most specific first (checked against the live sites in Nov 2026). They are hints, not
 * the whole search: `findComposer` only accepts a visible, editable element, and when none of these match
 * it falls back to any visible editable box that looks like a chat composer. So a redesign that renames
 * the id, or a hidden duplicate composer left in the DOM, no longer hides the button.
 */

const CHATGPT_SELECTORS = [
  "#prompt-textarea[contenteditable='true']",
  "div#prompt-textarea",
  "textarea#prompt-textarea",
  // Signed-out and narrow layouts (seen live 2026-11-26): a plain textarea in the composer form.
  "form textarea#mobile-composer-prompt",
  "form div.ProseMirror[contenteditable='true']",
  "form textarea",
];

const CLAUDE_SELECTORS = [
  "[data-testid='chat-input'][contenteditable='true']",
  "div.ProseMirror[contenteditable='true']",
  "fieldset div[contenteditable='true']",
  "div[contenteditable='true'][role='textbox']",
];

export const chatgptAdapter: PlatformAdapter = {
  id: "chatgpt",
  name: "ChatGPT",
  selectors: CHATGPT_SELECTORS,
  matches: (loc) => loc.hostname === "chatgpt.com" || loc.hostname.endsWith(".chatgpt.com"),
  findInput: (root = document) => findComposer(root, CHATGPT_SELECTORS)?.el ?? null,
  read: readText,
  write: writeText,
};

export const claudeAdapter: PlatformAdapter = {
  id: "claude",
  name: "Claude",
  selectors: CLAUDE_SELECTORS,
  matches: (loc) => loc.hostname === "claude.ai",
  findInput: (root = document) => findComposer(root, CLAUDE_SELECTORS)?.el ?? null,
  read: readText,
  write: writeText,
};

export const adapters: PlatformAdapter[] = [chatgptAdapter, claudeAdapter];

export function adapterFor(loc: Location | URL): PlatformAdapter | null {
  return adapters.find((a) => a.matches(loc)) ?? null;
}
