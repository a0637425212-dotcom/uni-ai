/** DOM helpers shared by adapters. Written defensively: host pages change without notice. */

export function readText(el: HTMLElement): string {
  if (el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement) return el.value;
  // innerText keeps paragraph breaks. Without layout (jsdom), join block children by line.
  const text =
    typeof el.innerText === "string"
      ? el.innerText
      : el.children.length > 0
        ? Array.from(el.children, (c) => c.textContent ?? "").join("\n")
        : (el.textContent ?? "");
  return text.replace(/ /g, " ").replace(/\n{3,}/g, "\n\n").trim();
}

function normalize(s: string): string {
  return s.replace(/\s+/g, " ").trim();
}

/** Sets a React-controlled <textarea> value so the framework notices. */
function writeNative(el: HTMLTextAreaElement | HTMLInputElement, text: string): void {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
  setter ? setter.call(el, text) : (el.value = text);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

function selectAll(el: HTMLElement): void {
  el.focus();
  const sel = el.ownerDocument.getSelection();
  if (!sel) return;
  const range = el.ownerDocument.createRange();
  range.selectNodeContents(el);
  sel.removeAllRanges();
  sel.addRange(range);
}

/**
 * Rich editors (ProseMirror, Lexical) ignore direct DOM edits. Strategies, in order:
 *   1. synthetic paste: editors parse it into proper paragraphs
 *   2. execCommand("insertText"): deprecated but still supported for editing hosts
 *   3. direct DOM replacement + input event: last resort
 * After each one, read back to confirm the text landed.
 */
export async function writeText(el: HTMLElement, text: string): Promise<boolean> {
  if (el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement) {
    writeNative(el, text);
    return normalize(el.value) === normalize(text);
  }

  const landed = () => normalize(readText(el)) === normalize(text);
  const settle = () => new Promise((r) => setTimeout(r, 30));

  try {
    selectAll(el);
    const data = new DataTransfer();
    data.setData("text/plain", text);
    el.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
    await settle();
    if (landed()) return true;
  } catch {
    /* DataTransfer / ClipboardEvent unavailable */
  }

  try {
    selectAll(el);
    if (typeof el.ownerDocument.execCommand === "function" && el.ownerDocument.execCommand("insertText", false, text)) {
      await settle();
      if (landed()) return true;
    }
  } catch {
    /* execCommand unsupported */
  }

  el.replaceChildren(
    ...text.split("\n").map((line) => {
      const p = el.ownerDocument.createElement("p");
      p.textContent = line;
      return p;
    }),
  );
  el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertReplacementText", data: text }));
  await settle();
  return landed();
}
