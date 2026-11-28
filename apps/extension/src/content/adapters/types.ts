import type { PlatformId } from "@uni/shared";

/**
 * A platform adapter knows how to find, read and write the prompt box of one
 * AI chat product. Adapters never submit the prompt: the user always presses Send.
 */
export interface PlatformAdapter {
  id: PlatformId;
  name: string;
  /** Known composer selectors, most specific first. Hints for `findComposer`, which also checks visibility. */
  selectors: readonly string[];
  matches(location: Location | URL): boolean;
  /** Returns the editable prompt element, or null if it isn't on the page (yet). */
  findInput(root?: ParentNode): HTMLElement | null;
  read(el: HTMLElement): string;
  /** Replaces the prompt text. Resolves true when the page reflects the new text. */
  write(el: HTMLElement, text: string): Promise<boolean>;
}
