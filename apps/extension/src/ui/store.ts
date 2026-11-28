import { create } from "zustand";
import type { OptimizationMode, OptimizeResponse } from "@uni/shared";

type Phase =
  | { kind: "idle" }
  | { kind: "running"; prompt: string }
  | { kind: "done"; result: OptimizeResponse; applied: boolean }
  | { kind: "error"; code: string; message: string };

interface PanelState {
  phase: Phase;
  mode: OptimizationMode;
  setMode: (m: OptimizationMode) => void;
  start: (prompt: string) => void;
  succeed: (result: OptimizeResponse) => void;
  fail: (code: string, message: string) => void;
  markApplied: () => void;
  reset: () => void;
}

export const usePanel = create<PanelState>((set) => ({
  phase: { kind: "idle" },
  mode: "auto",
  setMode: (mode) => set({ mode }),
  start: (prompt) => set({ phase: { kind: "running", prompt } }),
  succeed: (result) => set({ phase: { kind: "done", result, applied: false } }),
  fail: (code, message) => set({ phase: { kind: "error", code, message } }),
  markApplied: () => set((s) => (s.phase.kind === "done" ? { phase: { ...s.phase, applied: true } } : s)),
  reset: () => set({ phase: { kind: "idle" } }),
}));
