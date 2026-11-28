/**
 * The hero's WebGL scene (three.js). Loaded only by HeroVisual, after the page has loaded, on a desktop with
 * motion allowed. It draws the same graph as the static SVG (graph.ts) with depth, an entrance, orange pulses
 * that travel one path at a time, and a small parallax that follows the pointer. It stops rendering while the
 * hero is off screen or the tab is hidden, and everything is disposed on unmount.
 */
import {
  AdditiveBlending,
  BufferGeometry,
  CircleGeometry,
  Color,
  CubicBezierCurve3,
  EdgesGeometry,
  Group,
  IcosahedronGeometry,
  Line,
  LineBasicMaterial,
  LineSegments,
  Mesh,
  MeshBasicMaterial,
  PerspectiveCamera,
  RingGeometry,
  Scene,
  ShaderMaterial,
  Vector3,
  WebGLRenderer,
  type Material,
} from "three";
import { EDGES, NODES, VIEW, curve, type GraphNode } from "./graph";

const ACCENT = new Color("#ff801f");
const WHITE = new Color("#f0f0f0");
const BASE: Record<GraphNode["kind"], number> = { intent: 0.42, core: 0.26, domain: 0.075, platform: 0.075 };
const CAMERA_Z = 1400;
const ENTRANCE_MS = 1600;
const SEGMENT_MS = 820;
const SPAWN_MS = 1500;
const TRAIL = 7;

const toWorld = (n: { x: number; y: number; z: number }) => new Vector3(n.x - VIEW.w / 2, VIEW.h / 2 - n.y, n.z);
const ease = (t: number) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3);

interface EdgeObj {
  key: string;
  from: GraphNode;
  curve: CubicBezierCurve3;
  line: Line<BufferGeometry, LineBasicMaterial>;
  count: number;
  heat: number;
}

interface NodeObj {
  node: GraphNode;
  group: Group;
  flash: number;
  fill?: MeshBasicMaterial;
}

interface Pulse {
  path: EdgeObj[];
  t0: number;
  head: Mesh<CircleGeometry, MeshBasicMaterial>;
  glow: Mesh<CircleGeometry, MeshBasicMaterial>;
  trail: Mesh<CircleGeometry, MeshBasicMaterial>[];
  lastSeg: number;
}

export function mountScene(host: HTMLElement, labels: Map<string, HTMLElement>, onReady: () => void): () => void {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.setAttribute("aria-hidden", "true");
  host.appendChild(canvas);

  const scene = new Scene();
  const camera = new PerspectiveCamera((2 * Math.atan(VIEW.h / 2 / CAMERA_Z) * 180) / Math.PI, VIEW.w / VIEW.h, 10, 5000);
  camera.position.set(0, 0, CAMERA_Z);

  const world = new Group();
  scene.add(world);

  const disposables: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(x: T) => (disposables.push(x), x);

  /* ---------- edges ---------- */
  const byKey = new Map<string, EdgeObj>();
  const nodeById = new Map(NODES.map((n) => [n.id, n]));
  const edges: EdgeObj[] = EDGES.map((e) => {
    const a = nodeById.get(e.from)!;
    const b = nodeById.get(e.to)!;
    const { c1, c2 } = curve(a, b);
    const za = a.z;
    const zb = b.z;
    const c = new CubicBezierCurve3(
      toWorld(a),
      toWorld({ ...c1, z: (za * 2 + zb) / 3 }),
      toWorld({ ...c2, z: (za + zb * 2) / 3 }),
      toWorld(b),
    );
    const pts = c.getPoints(56);
    const geo = keep(new BufferGeometry().setFromPoints(pts));
    const mat = keep(new LineBasicMaterial({ color: WHITE.clone(), transparent: true, opacity: 0, depthWrite: false }));
    const line = new Line(geo, mat);
    geo.setDrawRange(0, 0);
    world.add(line);
    const obj = { key: `${e.from}>${e.to}`, from: a, curve: c, line, count: pts.length, heat: 0 };
    byKey.set(obj.key, obj);
    return obj;
  });

  /* ---------- nodes ---------- */
  const glowUniforms = { uColor: { value: ACCENT }, uAlpha: { value: 0 } };
  const glowMat = keep(
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms: glowUniforms,
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
      fragmentShader:
        "uniform vec3 uColor; uniform float uAlpha; varying vec2 vUv; void main(){ float d = distance(vUv, vec2(0.5)) * 2.0; float a = pow(max(0.0, 1.0 - d), 2.2) * uAlpha; gl_FragColor = vec4(uColor * a, a); }",
    }),
  );
  const basic = (color: Color, opacity: number) =>
    keep(new MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false }));

  let coreSpin: Group | undefined;
  const nodes: NodeObj[] = NODES.map((n) => {
    const g = new Group();
    g.position.copy(toWorld(n));
    let fill: MeshBasicMaterial | undefined;
    if (n.kind === "core") {
      const glow = new Mesh(keep(new CircleGeometry(170, 48)), glowMat);
      glow.position.z = -2;
      g.add(glow);
      const ring1 = new Mesh(keep(new RingGeometry(63.5, 64.5, 96)), basic(WHITE, 0.16));
      const ring2 = new Mesh(keep(new RingGeometry(84, 84.8, 96)), basic(WHITE, 0.07));
      g.add(ring1, ring2);
      coreSpin = new Group();
      const ico = new LineSegments(
        keep(new EdgesGeometry(keep(new IcosahedronGeometry(38, 1)))),
        keep(new LineBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.7, depthWrite: false })),
      );
      coreSpin.add(ico);
      g.add(coreSpin);
      fill = basic(ACCENT, 1);
      g.add(new Mesh(keep(new CircleGeometry(7, 32)), fill));
    } else if (n.kind === "domain") {
      const diamond = new Mesh(keep(new RingGeometry(9, 10.4, 4)), basic(WHITE, 0.9));
      g.add(diamond);
      fill = basic(ACCENT, 0.9);
      g.add(new Mesh(keep(new CircleGeometry(2.6, 16)), fill));
    } else if (n.kind === "intent") {
      g.add(new Mesh(keep(new RingGeometry(11, 12.2, 48)), basic(WHITE, 0.95)));
      fill = basic(WHITE.clone(), 1);
      g.add(new Mesh(keep(new CircleGeometry(3.6, 24)), fill));
    } else {
      g.add(new Mesh(keep(new RingGeometry(6, 7.1, 40)), basic(WHITE, 0.75)));
      fill = basic(ACCENT, 0);
      g.add(new Mesh(keep(new CircleGeometry(3, 20)), fill));
    }
    g.scale.setScalar(0.001);
    world.add(g);
    return { node: n, group: g, flash: 0, fill };
  });
  const nodeObj = new Map(nodes.map((o) => [o.node.id, o]));

  /* ---------- pulses ---------- */
  const headGeo = keep(new CircleGeometry(3.2, 20));
  const glowGeo = keep(new CircleGeometry(11, 24));
  const pulses: Pulse[] = [];
  let spawnIndex = 0;
  // Pointing at a domain or an AI routes the next request through it, so the graph answers the visitor.
  const focus: { d: number | null; p: number | null } = { d: null, p: null };
  const spawn = (now: number) => {
    const d = focus.d ?? spawnIndex % 4;
    const p = focus.p ?? Math.floor((spawnIndex * 5 + 1) % 7);
    spawnIndex += 1;
    const path = [byKey.get("intent>core")!, byKey.get(`core>d${d}`)!, byKey.get(`d${d}>p${p}`)!];
    const head = new Mesh(headGeo, new MeshBasicMaterial({ color: ACCENT, transparent: true, depthWrite: false }));
    const glow = new Mesh(glowGeo, new MeshBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.22, blending: AdditiveBlending, depthWrite: false }));
    const trail = Array.from({ length: TRAIL }, (_, i) => {
      const m = new Mesh(headGeo, new MeshBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.5 * (1 - i / TRAIL), depthWrite: false }));
      m.scale.setScalar(1 - i / (TRAIL + 2));
      world.add(m);
      return m;
    });
    world.add(head, glow);
    pulses.push({ path, t0: now, head, glow, trail, lastSeg: -1 });
  };
  const removePulse = (p: Pulse) => {
    for (const m of [p.head, p.glow, ...p.trail]) {
      world.remove(m);
      m.material.dispose();
    }
  };

  /* ---------- pointer parallax ---------- */
  const pointer = { x: 0, y: 0, tx: 0, ty: 0, vx: -1e4, vy: -1e4 };
  const onMove = (e: PointerEvent) => {
    const r = host.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;
    const ny = (e.clientY - r.top) / r.height;
    pointer.tx = (nx - 0.5) * 2;
    pointer.ty = (ny - 0.5) * 2;
    pointer.vx = nx * VIEW.w;
    pointer.vy = ny * VIEW.h;
    setHover(nearestNode(pointer.vx, pointer.vy));
  };
  const onLeave = () => {
    pointer.tx = 0;
    pointer.ty = 0;
    pointer.vx = pointer.vy = -1e4;
    setHover(null);
  };
  let hovered: string | null = null;
  let hoverSpawn = false;
  const nearestNode = (x: number, y: number) => {
    let best: string | null = null;
    let dist = 64;
    for (const n of NODES) {
      if (n.kind !== "domain" && n.kind !== "platform") continue;
      // platform labels sit to the right of their node: count the label as part of the target
      const dx = n.kind === "platform" ? Math.max(0, Math.abs(x - (n.x + 40)) - 44) : x - n.x;
      const d = Math.hypot(dx, y - n.y);
      if (d < dist) {
        dist = d;
        best = n.id;
      }
    }
    return best;
  };
  const setHover = (id: string | null) => {
    if (id === hovered) return;
    if (hovered) delete labels.get(hovered)?.dataset.hot;
    hovered = id;
    focus.d = id?.startsWith("d") ? Number(id.slice(1)) : null;
    focus.p = id?.startsWith("p") ? Number(id.slice(1)) : null;
    if (id) {
      labels.get(id)?.setAttribute("data-hot", "");
      hoverSpawn = true;
    }
    host.style.cursor = id ? "pointer" : "";
  };
  const area = host.parentElement ?? host;
  area.addEventListener("pointermove", onMove);
  area.addEventListener("pointerleave", onLeave);

  /* ---------- size ---------- */
  let width = 0;
  let height = 0;
  const resize = () => {
    const r = host.getBoundingClientRect();
    width = Math.max(1, Math.round(r.width));
    height = Math.max(1, Math.round(r.height));
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  };
  resize();
  const ro = new ResizeObserver(resize);
  ro.observe(host);

  /* ---------- run only when visible ---------- */
  let visible = true;
  const io = new IntersectionObserver((entries) => {
    visible = entries[entries.length - 1]?.isIntersecting ?? visible;
    if (visible) loop();
  });
  io.observe(host);
  const onVis = () => !document.hidden && loop();
  document.addEventListener("visibilitychange", onVis);

  const v = new Vector3();
  const startAt = performance.now();
  let lastSpawn = startAt + ENTRANCE_MS - SPAWN_MS + 200;
  let raf = 0;
  let ready = false;
  let prev = startAt;

  const placeLabels = () => {
    world.updateMatrixWorld();
    for (const o of nodes) {
      const el = labels.get(o.node.id);
      if (!el) continue;
      v.copy(o.group.position).applyMatrix4(world.matrixWorld).project(camera);
      const px = ((v.x + 1) / 2) * width - (o.node.x / VIEW.w) * width;
      const py = ((1 - v.y) / 2) * height - (o.node.y / VIEW.h) * height;
      el.style.transform = `translate3d(${px.toFixed(1)}px, ${py.toFixed(1)}px, 0)`;
    }
  };

  function frame(now: number) {
    raf = 0;
    if (!visible || document.hidden) return;
    const dt = Math.min(64, now - prev);
    prev = now;
    const t = now - startAt;

    // pointer parallax, eased
    pointer.x += (pointer.tx - pointer.x) * Math.min(1, dt / 220);
    pointer.y += (pointer.ty - pointer.y) * Math.min(1, dt / 220);
    world.rotation.y = pointer.x * 0.11;
    world.rotation.x = pointer.y * 0.07;

    // entrance: lines draw left to right, nodes grow in after their incoming line
    for (const e of edges) {
      const delay = (e.from.x / VIEW.w) * 900;
      const k = ease((t - delay) / 700);
      e.line.geometry.setDrawRange(0, Math.ceil(e.count * k));
      e.heat = Math.max(0, e.heat - dt / 900);
      const base = BASE[e.from.kind] * k;
      e.line.material.opacity = base + e.heat * 0.75;
      e.line.material.color.copy(WHITE).lerp(ACCENT, Math.min(1, e.heat * 1.4));
    }
    for (const o of nodes) {
      const delay = (o.node.x / VIEW.w) * 900 + 260;
      const k = ease((t - delay) / 620);
      const near = Math.hypot(pointer.vx - o.node.x, pointer.vy - o.node.y) < 70 ? 0.18 : 0;
      o.flash = Math.max(0, o.flash - dt / 700);
      const s = Math.max(0.001, k * (1 + near + o.flash * 0.45));
      o.group.scale.setScalar(o.group.scale.x + (s - o.group.scale.x) * Math.min(1, dt / 90));
      if (o.node.kind === "platform" && o.fill) o.fill.opacity = o.flash;
      if (o.node.kind === "intent" && o.fill) o.fill.color.copy(WHITE).lerp(ACCENT, o.flash);
    }
    const coreK = ease((t - 380) / 900);
    glowUniforms.uAlpha.value = 0.34 * coreK + nodeObj.get("core")!.flash * 0.2;
    if (coreSpin) {
      coreSpin.rotation.x += dt * 0.00018;
      coreSpin.rotation.y += dt * 0.00031;
    }

    // pulses: one path at a time, a new one every SPAWN_MS
    if (now - lastSpawn > SPAWN_MS || (hoverSpawn && now - lastSpawn > 380 && t > ENTRANCE_MS)) {
      spawn(now);
      lastSpawn = now;
      hoverSpawn = false;
    }
    if (hovered) {
      // keep the hovered node's lines warm while the pointer rests on it
      for (const e of edges) if (e.key.includes(hovered)) e.heat = Math.max(e.heat, 0.32);
    }
    for (let i = pulses.length - 1; i >= 0; i--) {
      const p = pulses[i]!;
      const u = (now - p.t0) / SEGMENT_MS;
      const seg = Math.floor(u);
      if (seg >= p.path.length + 1) {
        removePulse(p);
        pulses.splice(i, 1);
        continue;
      }
      const edge = p.path[seg];
      if (seg !== p.lastSeg && edge) {
        edge.heat = 1;
        const from = nodeObj.get(edge.key.split(">")[0]!);
        if (from) from.flash = 1;
        p.lastSeg = seg;
      }
      if (seg >= p.path.length) {
        const end = nodeObj.get(p.path[p.path.length - 1]!.key.split(">")[1]!);
        if (end && p.lastSeg !== seg) {
          end.flash = 1;
          p.lastSeg = seg;
        }
        const fade = 1 - (u - p.path.length);
        p.head.material.opacity = fade;
        p.glow.material.opacity = 0.22 * fade;
        p.trail.forEach((m) => (m.material.opacity *= 0.86));
        continue;
      }
      if (!edge) continue;
      const local = ease(u - seg) * 0.94 + (u - seg) * 0.06;
      edge.curve.getPoint(local, p.head.position);
      p.glow.position.copy(p.head.position);
      p.trail.forEach((m, j) => {
        const back = local - (j + 1) * 0.022;
        if (back >= 0) {
          edge.curve.getPoint(back, m.position);
          m.visible = true;
        } else m.visible = false;
      });
    }

    renderer.render(scene, camera);
    placeLabels();
    if (!ready) {
      ready = true;
      onReady();
    }
    loop();
  }

  function loop() {
    if (!raf && visible && !document.hidden) raf = requestAnimationFrame(frame);
  }
  loop();

  return () => {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    visible = false;
    io.disconnect();
    ro.disconnect();
    document.removeEventListener("visibilitychange", onVis);
    area.removeEventListener("pointermove", onMove);
    area.removeEventListener("pointerleave", onLeave);
    pulses.forEach(removePulse);
    pulses.length = 0;
    for (const d of disposables) d.dispose();
    for (const o of nodes) o.group.traverse((c) => ((c as Mesh).material as Material | undefined)?.dispose?.());
    renderer.dispose();
    renderer.forceContextLoss();
    canvas.remove();
    labels.forEach((el) => (el.style.transform = ""));
  };
}
