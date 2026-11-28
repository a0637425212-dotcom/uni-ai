/**
 * The hero graph: human intention → UNI.AI engine → professional expertise → target AI.
 * One layout in a 1200 × 720 space is shared by the static SVG and the WebGL scene, so both draw
 * the same picture and the HTML labels sit in the same place. Phones get a vertical layout (SVG only).
 */

export type NodeKind = "intent" | "core" | "domain" | "platform";

export interface GraphNode {
  id: string;
  label: string;
  kind: NodeKind;
  x: number;
  y: number;
  /** Depth in the WebGL scene; the SVG ignores it. */
  z: number;
}

export const VIEW = { w: 1200, h: 720 };

const DOMAINS = ["Data & AI", "Creative", "Development", "Business"];
export const PLATFORMS = ["ChatGPT", "Claude", "Gemini", "Perplexity", "Grok", "DeepSeek", "Le Chat"];

export const NODES: GraphNode[] = [
  { id: "intent", label: "Your intention", kind: "intent", x: 80, y: 360, z: 40 },
  { id: "core", label: "UNI.AI engine", kind: "core", x: 420, y: 360, z: 0 },
  ...DOMAINS.map((label, i) => ({
    id: `d${i}`,
    label,
    kind: "domain" as const,
    x: 735,
    y: 168 + i * 128,
    z: 60 - i * 10,
  })),
  ...PLATFORMS.map((label, i) => ({
    id: `p${i}`,
    label,
    kind: "platform" as const,
    x: 1030,
    y: 96 + i * 88,
    z: -40,
  })),
];

export interface GraphEdge {
  from: string;
  to: string;
}

export const EDGES: GraphEdge[] = [
  { from: "intent", to: "core" },
  ...DOMAINS.map((_, i) => ({ from: "core", to: `d${i}` })),
  ...DOMAINS.flatMap((_, i) => PLATFORMS.map((_, j) => ({ from: `d${i}`, to: `p${j}` }))),
];

export const byId = (id: string) => NODES.find((n) => n.id === id)!;

/** A gentle S-curve between two points: control points sit halfway across, at each end's height. */
export function curve(a: { x: number; y: number }, b: { x: number; y: number }) {
  const mx = (a.x + b.x) / 2;
  return { c1: { x: mx, y: a.y }, c2: { x: mx, y: b.y } };
}

export function pathD(a: GraphNode, b: GraphNode) {
  const { c1, c2 } = curve(a, b);
  return `M${a.x} ${a.y}C${c1.x} ${c1.y} ${c2.x} ${c2.y} ${b.x} ${b.y}`;
}

/* ---------- phone layout (360 × 500), vertical; the platforms follow as a list under the SVG ---------- */

export const VIEW_V = { w: 360, h: 500 };

export const NODES_V: GraphNode[] = [
  { id: "intent", label: "Your intention", kind: "intent", x: 180, y: 36, z: 0 },
  { id: "core", label: "UNI.AI engine", kind: "core", x: 180, y: 176, z: 0 },
  ...DOMAINS.map((label, i) => ({ id: `d${i}`, label, kind: "domain" as const, x: 45 + i * 90, y: 330, z: 0 })),
  { id: "target", label: "Your AI", kind: "platform", x: 180, y: 462, z: 0 },
];

export const EDGES_V: GraphEdge[] = [
  { from: "intent", to: "core" },
  ...DOMAINS.flatMap((_, i) => [
    { from: "core", to: `d${i}` },
    { from: `d${i}`, to: "target" },
  ]),
];

export function pathDV(a: GraphNode, b: GraphNode) {
  const my = (a.y + b.y) / 2;
  return `M${a.x} ${a.y}C${a.x} ${my} ${b.x} ${my} ${b.x} ${b.y}`;
}
