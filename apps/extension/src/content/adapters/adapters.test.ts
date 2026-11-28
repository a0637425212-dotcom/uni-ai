import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { anchorRect, describe as describeEl, findComposer } from "./detect";
import { adapterFor, chatgptAdapter, claudeAdapter } from "./index";

/**
 * Fixtures mirror the structure of the real pages (simplified). jsdom has no
 * ProseMirror, so writes exercise the DOM fallback path. The paste path is
 * covered manually on the live sites (see docs/extension-testing.md).
 */

/**
 * jsdom has no layout, so every box would be 0x0 and "invisible". Fake it: an element's box comes from its
 * `data-rect="x,y,w,h"` attribute, or a typical composer box (700x40 near the bottom of an 800px window).
 * Inside a `display:none` ancestor the box is empty, as in a browser.
 */
function fakeLayout() {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const hidden = this.closest("[style*='display: none'], [style*='display:none']");
    const [x = 0, y = 0, w = 0, h = 0] = hidden ? [] : (this.dataset.rect?.split(",").map(Number) ?? [100, 600, 700, 40]);
    return { x, y, width: w, height: h, top: y, left: x, right: x + w, bottom: y + h, toJSON: () => ({}) } as DOMRect;
  });
}

beforeEach(() => {
  document.body.innerHTML = "";
  fakeLayout();
});
afterEach(() => {
  vi.restoreAllMocks();
});

describe("adapterFor", () => {
  it("routes hosts to adapters", () => {
    expect(adapterFor(new URL("https://chatgpt.com/c/123"))?.id).toBe("chatgpt");
    expect(adapterFor(new URL("https://claude.ai/new"))?.id).toBe("claude");
    expect(adapterFor(new URL("https://example.com"))).toBeNull();
    expect(adapterFor(new URL("https://claude.ai.evil.com"))).toBeNull();
  });
});

describe("ChatGPT adapter", () => {
  it("finds, reads and writes the contenteditable prompt box", async () => {
    document.body.innerHTML = `<form><div id="prompt-textarea" contenteditable="true"><p>Create an ad for my perfume brand.</p></div></form>`;
    const el = chatgptAdapter.findInput()!;
    expect(el).not.toBeNull();
    expect(chatgptAdapter.read(el)).toBe("Create an ad for my perfume brand.");
    expect(await chatgptAdapter.write(el, "Line one\nLine two")).toBe(true);
    expect(el.querySelectorAll("p")).toHaveLength(2);
  });

  it("falls back to a plain textarea and fires input events", async () => {
    document.body.innerHTML = `<form><textarea id="prompt-textarea"></textarea></form>`;
    const el = chatgptAdapter.findInput() as HTMLTextAreaElement;
    let fired = 0;
    el.addEventListener("input", () => fired++);
    expect(await chatgptAdapter.write(el, "optimized")).toBe(true);
    expect(el.value).toBe("optimized");
    expect(fired).toBe(1);
  });

  it("picks the composer textarea over other textareas on the page", async () => {
    // Live layout seen 2026-11-26 (signed out): many forms, the composer is #mobile-composer-prompt.
    document.body.innerHTML = `<form><textarea id="feedback"></textarea></form>
      <form><textarea id="mobile-composer-prompt" placeholder="Ask ChatGPT"></textarea></form>`;
    const el = chatgptAdapter.findInput() as HTMLTextAreaElement;
    expect(el.id).toBe("mobile-composer-prompt");
    expect(await chatgptAdapter.write(el, "UNI test é à — نص")).toBe(true);
    expect(el.value).toBe("UNI test é à — نص");
  });

  it("returns null when the input is missing or disabled", () => {
    expect(chatgptAdapter.findInput()).toBeNull();
    document.body.innerHTML = `<form><textarea id="prompt-textarea" disabled></textarea></form>`;
    expect(chatgptAdapter.findInput()).toBeNull();
  });
});

describe("Claude adapter", () => {
  it("finds the ProseMirror editor", async () => {
    document.body.innerHTML = `<fieldset><div class="ProseMirror" contenteditable="true"><p>hello</p></div></fieldset>`;
    const el = claudeAdapter.findInput()!;
    expect(claudeAdapter.read(el)).toBe("hello");
    expect(await claudeAdapter.write(el, "better hello")).toBe(true);
    expect(claudeAdapter.read(el)).toBe("better hello");
  });

  it("ignores non-editable lookalikes", () => {
    document.body.innerHTML = `<div class="ProseMirror" contenteditable="false">read only</div>`;
    expect(claudeAdapter.findInput()).toBeNull();
  });
});

describe("findComposer (resilient detection)", () => {
  it("skips a hidden composer and picks the visible one", () => {
    // The failure mode behind "no button" reports: the first selector matches a copy that is in the DOM but hidden.
    document.body.innerHTML = `
      <div style="display: none"><form><div id="prompt-textarea" contenteditable="true"></div></form></div>
      <form><textarea id="mobile-composer-prompt" placeholder="Ask anything"></textarea></form>`;
    expect(chatgptAdapter.findInput()?.id).toBe("mobile-composer-prompt");
  });

  it("skips zero-size, aria-hidden, inert and disabled candidates", () => {
    document.body.innerHTML = `
      <form><div id="prompt-textarea" contenteditable="true" data-rect="0,0,0,0"></div></form>
      <form aria-hidden="true"><textarea id="prompt-textarea"></textarea></form>
      <form inert><textarea placeholder="Ask"></textarea></form>
      <form><textarea disabled placeholder="Ask"></textarea></form>`;
    expect(chatgptAdapter.findInput()).toBeNull();
  });

  it("falls back to a visible chat-like box when no known selector matches (after a redesign)", () => {
    document.body.innerHTML = `
      <div><input type="search" placeholder="Search chats"></div>
      <main><div class="composer-v9"><div contenteditable="true" role="textbox" aria-label="Message ChatGPT"></div></div></main>`;
    const found = findComposer(document, chatgptAdapter.selectors);
    expect(found?.via).toBe("heuristic");
    expect(found?.el.getAttribute("aria-label")).toBe("Message ChatGPT");
  });

  it("ignores unrelated editable boxes outside a form without a chat-like label", () => {
    document.body.innerHTML = `<div contenteditable="true" aria-label="Edit title"></div><textarea name="notes"></textarea>`;
    expect(findComposer(document, chatgptAdapter.selectors)).toBeNull();
  });

  it("prefers known selectors over the heuristic", () => {
    document.body.innerHTML = `
      <form><textarea placeholder="Reply to thread" data-rect="100,200,700,40"></textarea></form>
      <form><div id="prompt-textarea" contenteditable="true"></div></form>`;
    expect(chatgptAdapter.findInput()?.id).toBe("prompt-textarea");
  });

  it("finds Claude's editor by placeholder when its classes change", () => {
    document.body.innerHTML = `<div><div contenteditable="true" class="tiptap-x"><p data-placeholder="How can I help you today?"></p></div></div>`;
    expect(claudeAdapter.findInput()).not.toBeNull();
  });

  it("anchors to the surrounding form box when it is the composer's frame", () => {
    document.body.innerHTML = `<form data-rect="80,560,740,110"><textarea id="mobile-composer-prompt" data-rect="100,580,600,24"></textarea></form>`;
    const el = chatgptAdapter.findInput()!;
    expect(anchorRect(el).top).toBe(560);
    expect(describeEl(el)).toBe("textarea#mobile-composer-prompt");
  });
});

describe("isChallengePage", () => {
  it("spots a Cloudflare bot check served on the chat URL", async () => {
    const { isChallengePage } = await import("./detect");
    expect(isChallengePage(document)).toBe(false);
    document.body.innerHTML = `<div id="challenge-stage"><iframe src="https://challenges.cloudflare.com/cdn-cgi/x"></iframe></div>`;
    expect(isChallengePage(document)).toBe(true);
  });
});
