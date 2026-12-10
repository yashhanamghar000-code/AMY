/**
 * Pixel Playground renderer: one <canvas>, isometric world, the AMY
 * character, camera (pan / zoom / reset) and hit-testing.
 *
 * Everything that moves for a reason (character, monitor, task board,
 * inbox pulse, publish beacon) is driven by `SceneState`, which comes
 * from real agent data. Stars and glow are ambient decoration only.
 */

import type { AgentMode } from "../agentModel";
import { CharacterController, type CharacterFrame } from "./controller";
import { boxBounds, drawBox, HH, HW, planeFloor, planeX, poly, project, topFace, type Box, type Pt } from "./iso";
import { FEET_Y, SPRITE_H, SPRITE_W, spriteFor } from "./sprites";

export type Target = "agent" | "workstation" | "board" | "inbox" | "beacon";

export interface SceneState {
  mode: AgentMode;
  connected: boolean;
  workspaceName: string;
  activity: string;
  skill: string | null;
  progress: number | null;
  board: { pending: number; active: number; done: number; failed: number };
  receivedSignal: number;
  postSignal: { at: number; ok: boolean } | null;
}

export interface EngineCallbacks {
  onSelect: (target: Target) => void;
  onHover?: (target: Target | null) => void;
}

const SCALE = 3; // sprite pixels → world px at zoom 1
const FONT = '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace';

const PLATFORM: Record<string, { top: string; left: string; right: string; edge: string }> = {
  main: { top: "#0c1322", left: "#081020", right: "#060b17", edge: "rgba(56,189,248,.85)" },
  side: { top: "#0b1120", left: "#070d1a", right: "#050914", edge: "rgba(56,189,248,.55)" },
};

interface Platform {
  box: Box;
  kind: "main" | "side";
  grid: boolean;
}

const PLATFORMS: Platform[] = [
  { box: { x: 13.5, y: -5, z: -2.2, w: 6, d: 5, h: 0.5 }, kind: "side", grid: true },
  { box: { x: -7.5, y: 0.5, z: -0.9, w: 5.5, d: 6, h: 0.5 }, kind: "side", grid: true },
  { box: { x: 0, y: 0, z: -0.6, w: 12, d: 10, h: 0.6 }, kind: "main", grid: true },
  { box: { x: 3, y: 12, z: -2.6, w: 7, d: 5, h: 0.5 }, kind: "side", grid: true },
];

const BRIDGE: Box = { x: -2, y: 3, z: -0.45, w: 2, d: 1.2, h: 0.12 };

const DESK: Box = { x: 8.8, y: 3.4, z: 0, w: 1.9, d: 0.8, h: 0.7 };
const MONITOR: Box = { x: 9.2, y: 3.5, z: 0.72, w: 1.0, d: 0.1, h: 0.62 };
const KEYBOARD: Box = { x: 9.4, y: 3.95, z: 0.7, w: 0.65, d: 0.2, h: 0.04 };
const SEAT: Box = { x: 9.4, y: 4.85, z: 0.32, w: 0.62, d: 0.6, h: 0.1 };
const CHAIR_BACK: Box = { x: 9.4, y: 5.45, z: 0.42, w: 0.62, d: 0.1, h: 0.62 };
const BOARD = { x: 5, y: 0.2, z0: 0.25, z1: 2.05, w: 3.2 };
const INBOX = { x: 2.2, y: 8.4, r: 0.85 };
const BEACON: Box = { x: 10.9, y: 8.4, z: 0, w: 0.22, d: 0.22, h: 1.7 };
const HOLO = { x: 0.6, y: 0.05, z: 3.6, w: 3.8, h: 2.0 };

const STOOLS: Pt[] = [
  { x: 1.6, y: 4.6 },
  { x: 2.3, y: 3.6 },
  { x: 4.6, y: 6.9 },
  { x: -5.8, y: 2.2 },
  { x: -3.9, y: 4.6 },
  { x: 15.3, y: -3.5 },
  { x: 17.6, y: -1.6 },
  { x: 5.4, y: 14.2 },
];
const PLANTS: Pt[] = [
  { x: 0.6, y: 9.2 },
  { x: 11.3, y: 0.7 },
  { x: -6.8, y: 5.7 },
  { x: 18.6, y: -4.4 },
  { x: 8.9, y: 16.2 },
];

interface HitBox {
  target: Target;
  x: number;
  y: number;
  w: number;
  h: number;
  depth: number;
}

interface Star {
  x: number;
  y: number;
  r: number;
  phase: number;
  speed: number;
}

/** Deterministic pseudo-random (stable decoration between reloads). */
function rand(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

export class PlaygroundEngine {
  private ctx: CanvasRenderingContext2D | null;
  private character = new CharacterController();
  private state: SceneState | null = null;
  private raf = 0;
  private last = 0;
  private running = false;
  private width = 0;
  private height = 0;
  private dpr = 1;
  private camera = { x: 0, y: 0, zoom: 1 };
  private goal = { x: 0, y: 0, zoom: 1 };
  private hover: Target | null = null;
  private hits: HitBox[] = [];
  private stars: Star[] = [];
  private labels = new Map<string, HTMLElement>();
  private pointers = new Map<number, { x: number; y: number }>();
  private dragged = 0;
  private pinch = 0;
  private receivedSeen = 0;
  private packetAt = -1e9;
  private beaconAt = -1e9;
  private beaconOk = true;
  private postSeen = 0;
  private reduced = false;
  private resizeObserver: ResizeObserver | null = null;
  private cleanup: (() => void)[] = [];

  constructor(
    private canvas: HTMLCanvasElement,
    private callbacks: EngineCallbacks
  ) {
    this.ctx = canvas.getContext("2d");
    this.reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    const r = rand(42);
    this.stars = Array.from({ length: 150 }, () => ({
      x: r(),
      y: r(),
      r: r() < 0.85 ? 1 : 2,
      phase: r() * Math.PI * 2,
      speed: 0.2 + r() * 0.6,
    }));
    this.bind();
    this.resize();
    this.resetCamera(true);
    this.start();
  }

  /* ---------------- public API ---------------- */

  setState(next: SceneState) {
    const first = this.state === null;
    this.state = next;
    this.character.setMode(next.mode);
    if (first) {
      this.receivedSeen = next.receivedSignal;
    } else if (next.receivedSignal !== this.receivedSeen) {
      this.receivedSeen = next.receivedSignal;
      this.packetAt = performance.now();
    }
    if (next.postSignal && next.postSignal.at !== this.postSeen) {
      this.postSeen = next.postSignal.at;
      if (!first) {
        this.beaconAt = performance.now();
        this.beaconOk = next.postSignal.ok;
      }
    }
  }

  /** DOM element positioned above a world anchor each frame. */
  setLabel(key: "agent" | "workstation" | "board", el: HTMLElement | null) {
    if (el) this.labels.set(key, el);
    else this.labels.delete(key);
  }

  zoomBy(factor: number) {
    this.goal.zoom = clamp(this.goal.zoom * factor, 0.45, 2.6);
  }

  resetCamera(immediate = false) {
    const center = project(6.5, 5.5, 0);
    const fit = clamp(Math.min(this.width / 1050, this.height / 720), 0.55, 1.7);
    this.goal = { x: center.x, y: center.y - 20, zoom: fit };
    if (immediate) this.camera = { ...this.goal };
  }

  focusAgent() {
    const p = project(this.character.x, this.character.y, 0);
    this.goal = { x: p.x, y: p.y - 40, zoom: clamp(Math.max(this.goal.zoom, 1.4), 0.45, 2.6) };
  }

  /** Visible mode, after on-screen pacing (for tests / overlays). */
  get shownMode(): AgentMode {
    return this.character.mode;
  }

  destroy() {
    this.running = false;
    cancelAnimationFrame(this.raf);
    this.resizeObserver?.disconnect();
    this.cleanup.forEach((fn) => fn());
    this.labels.clear();
  }

  /* ---------------- loop ---------------- */

  private start() {
    if (this.running || !this.ctx) return;
    this.running = true;
    this.last = performance.now();
    const tick = (now: number) => {
      if (!this.running) return;
      const dt = Math.min(0.05, (now - this.last) / 1000);
      this.last = now;
      this.character.update(dt, now);
      const k = 1 - Math.pow(0.001, dt);
      this.camera.x += (this.goal.x - this.camera.x) * k;
      this.camera.y += (this.goal.y - this.camera.y) * k;
      this.camera.zoom += (this.goal.zoom - this.camera.zoom) * k;
      this.draw(now);
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }

  private stop() {
    this.running = false;
    cancelAnimationFrame(this.raf);
  }

  private bind() {
    const on = <K extends keyof HTMLElementEventMap>(
      el: HTMLElement | Document | Window,
      type: K | string,
      fn: (e: never) => void,
      opts?: AddEventListenerOptions
    ) => {
      el.addEventListener(type, fn as EventListener, opts);
      this.cleanup.push(() => el.removeEventListener(type, fn as EventListener, opts));
    };

    on(document, "visibilitychange", () => (document.hidden ? this.stop() : this.start()));

    if (typeof ResizeObserver !== "undefined") {
      this.resizeObserver = new ResizeObserver(() => this.resize());
      this.resizeObserver.observe(this.canvas);
    }

    const c = this.canvas;
    on(c, "pointerdown", (e: PointerEvent) => {
      c.setPointerCapture?.(e.pointerId);
      this.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      this.dragged = 0;
      if (this.pointers.size === 2) this.pinch = this.pinchDistance();
    });
    on(c, "pointermove", (e: PointerEvent) => {
      const prev = this.pointers.get(e.pointerId);
      if (prev) {
        const dx = e.clientX - prev.x;
        const dy = e.clientY - prev.y;
        this.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (this.pointers.size === 2) {
          const d = this.pinchDistance();
          if (this.pinch) this.zoomBy(d / this.pinch);
          this.pinch = d;
          this.camera.zoom = this.goal.zoom;
        } else {
          this.dragged += Math.abs(dx) + Math.abs(dy);
          this.goal.x -= dx / this.camera.zoom;
          this.goal.y -= dy / this.camera.zoom;
          this.camera.x = this.goal.x;
          this.camera.y = this.goal.y;
        }
      }
      this.setHover(this.hitTest(e.clientX, e.clientY));
    });
    const up = (e: PointerEvent) => {
      const wasClick = this.pointers.size === 1 && this.dragged < 6;
      this.pointers.delete(e.pointerId);
      if (this.pointers.size < 2) this.pinch = 0;
      if (wasClick) {
        const target = this.hitTest(e.clientX, e.clientY);
        if (target) this.callbacks.onSelect(target);
      }
    };
    on(c, "pointerup", up);
    on(c, "pointercancel", (e: PointerEvent) => this.pointers.delete(e.pointerId));
    on(c, "pointerleave", () => this.setHover(null));
    on(
      c,
      "wheel",
      (e: WheelEvent) => {
        e.preventDefault();
        this.zoomBy(e.deltaY < 0 ? 1.12 : 1 / 1.12);
      },
      { passive: false }
    );
  }

  private pinchDistance() {
    const [a, b] = [...this.pointers.values()];
    return a && b ? Math.hypot(a.x - b.x, a.y - b.y) : 0;
  }

  private setHover(target: Target | null) {
    if (target === this.hover) return;
    this.hover = target;
    this.canvas.style.cursor = target ? "pointer" : "grab";
    this.callbacks.onHover?.(target);
  }

  private resize() {
    const rect = this.canvas.getBoundingClientRect();
    this.dpr = Math.min(2, window.devicePixelRatio || 1);
    this.width = Math.max(1, rect.width);
    this.height = Math.max(1, rect.height);
    this.canvas.width = Math.round(this.width * this.dpr);
    this.canvas.height = Math.round(this.height * this.dpr);
  }

  /* ---------------- hit-testing ---------------- */

  private toWorld(clientX: number, clientY: number): Pt {
    const rect = this.canvas.getBoundingClientRect();
    const sx = clientX - rect.left - this.width / 2;
    const sy = clientY - rect.top - this.height / 2;
    return { x: sx / this.camera.zoom + this.camera.x, y: sy / this.camera.zoom + this.camera.y };
  }

  private hitTest(clientX: number, clientY: number): Target | null {
    const p = this.toWorld(clientX, clientY);
    const found = this.hits
      .filter((h) => p.x >= h.x && p.x <= h.x + h.w && p.y >= h.y && p.y <= h.y + h.h)
      .sort((a, b) => b.depth - a.depth)[0];
    return found?.target ?? null;
  }

  /* ---------------- drawing ---------------- */

  private draw(now: number) {
    const ctx = this.ctx;
    if (!ctx || !this.state) return;
    const s = this.state;
    const t = now / 1000;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.imageSmoothingEnabled = false;
    this.background(ctx, t);

    const z = this.camera.zoom;
    ctx.setTransform(
      this.dpr * z,
      0,
      0,
      this.dpr * z,
      this.dpr * (this.width / 2 - this.camera.x * z),
      this.dpr * (this.height / 2 - this.camera.y * z)
    );
    this.hits = [];

    for (const p of PLATFORMS) this.platform(ctx, p);
    this.bridge(ctx);
    this.floorLabels(ctx);
    this.inbox(ctx, now);
    this.holo(ctx, s, t);

    const frame = this.character.frame(now);
    const drawables: { depth: number; draw: () => void }[] = [
      ...STOOLS.map((p) => ({ depth: p.x + p.y, draw: () => this.stool(ctx, p) })),
      ...PLANTS.map((p) => ({ depth: p.x + p.y, draw: () => this.plant(ctx, p, t) })),
      { depth: BOARD.x + BOARD.y + 1, draw: () => this.board(ctx, s) },
      { depth: 12.6, draw: () => this.desk(ctx, s, t) },
      { depth: 14.0, draw: () => drawBox(ctx, SEAT, { top: "#334155", left: "#1e293b", right: "#172033" }) },
      { depth: 15.2, draw: () => this.chairBack(ctx) },
      { depth: BEACON.x + BEACON.y, draw: () => this.beacon(ctx, now) },
      { depth: frame.x + frame.y + (frame.seated ? 0.1 : 0.4), draw: () => this.agent(ctx, frame, t) },
    ];
    drawables.sort((a, b) => a.depth - b.depth).forEach((d) => d.draw());

    this.packet(ctx, now);
    this.positionLabels(frame);
  }

  private background(ctx: CanvasRenderingContext2D, t: number) {
    const { width: w, height: h } = this;
    const g = ctx.createRadialGradient(w * 0.55, h * 0.35, 0, w * 0.5, h * 0.5, Math.max(w, h) * 0.8);
    g.addColorStop(0, "#0e1a33");
    g.addColorStop(0.55, "#070d1c");
    g.addColorStop(1, "#03060d");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
    const drift = this.reduced ? 0 : t;
    for (const star of this.stars) {
      const x = ((star.x * w - this.camera.x * 0.05 + drift * star.speed * 3) % w + w) % w;
      const y = ((star.y * h - this.camera.y * 0.05) % h + h) % h;
      const a = this.reduced ? 0.5 : 0.3 + 0.35 * (1 + Math.sin(t * star.speed * 2 + star.phase)) / 2;
      ctx.fillStyle = `rgba(186,230,253,${a})`;
      ctx.fillRect(Math.round(x), Math.round(y), star.r, star.r);
    }
  }

  private platform(ctx: CanvasRenderingContext2D, p: Platform) {
    const c = PLATFORM[p.kind];
    drawBox(ctx, p.box, c);
    const top = p.box.z + p.box.h;
    if (p.grid) {
      ctx.strokeStyle = p.kind === "main" ? "rgba(56,189,248,.13)" : "rgba(56,189,248,.08)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let i = 1; i < p.box.w; i += 1) {
        const a = project(p.box.x + i, p.box.y, top);
        const b = project(p.box.x + i, p.box.y + p.box.d, top);
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      for (let j = 1; j < p.box.d; j += 1) {
        const a = project(p.box.x, p.box.y + j, top);
        const b = project(p.box.x + p.box.w, p.box.y + j, top);
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      ctx.stroke();
    }
    ctx.save();
    ctx.shadowColor = "rgba(56,189,248,.9)";
    ctx.shadowBlur = p.kind === "main" ? 14 : 8;
    ctx.strokeStyle = c.edge;
    ctx.lineWidth = 1.5;
    poly(ctx, topFace(p.box));
    ctx.stroke();
    ctx.restore();
  }

  private bridge(ctx: CanvasRenderingContext2D) {
    drawBox(ctx, BRIDGE, { top: "#0d1628", left: "#08101e", right: "#060c18" }, "rgba(56,189,248,.35)");
  }

  private floorText(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, z = 0) {
    ctx.save();
    planeFloor(ctx, x, y, z);
    ctx.font = `700 6px ${FONT}`;
    const w = ctx.measureText(text).width + 8;
    ctx.fillStyle = "rgba(3,7,18,.75)";
    ctx.fillRect(0, 0, w, 10);
    ctx.strokeStyle = "rgba(148,163,184,.55)";
    ctx.lineWidth = 0.5;
    ctx.strokeRect(0, 0, w, 10);
    ctx.fillStyle = "#cbd5e1";
    ctx.fillText(text, 4, 7.2);
    ctx.restore();
  }

  private floorLabels(ctx: CanvasRenderingContext2D) {
    this.floorText(ctx, "WORKSTATION", 7.4, 6.0);
    this.floorText(ctx, "TASK BOARD", 5.2, 2.6);
    this.floorText(ctx, "INBOX", 1.6, 9.5);
    this.floorText(ctx, "PUBLISH", 10.2, 9.4);
    this.floorText(ctx, "ARCHIVE", -6.8, 6.1, -0.4);
  }

  private inbox(ctx: CanvasRenderingContext2D, now: number) {
    const since = (now - this.packetAt) / 1000;
    const pulse = since < 1.6 ? 1 - since / 1.6 : 0;
    ctx.save();
    planeFloor(ctx, INBOX.x, INBOX.y);
    const r = INBOX.r * 16;
    ctx.strokeStyle = `rgba(34,211,238,${0.45 + pulse * 0.5})`;
    ctx.lineWidth = 1.2;
    ctx.shadowColor = "rgba(34,211,238,.9)";
    ctx.shadowBlur = 6 + pulse * 18;
    for (const k of [1, 0.66]) {
      ctx.beginPath();
      ctx.arc(0, 0, r * k + pulse * 6, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.fillStyle = `rgba(34,211,238,${0.08 + pulse * 0.25})`;
    ctx.beginPath();
    ctx.arc(0, 0, r * 0.66, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    const c = project(INBOX.x, INBOX.y);
    this.hits.push({ target: "inbox", x: c.x - 30, y: c.y - 16, w: 60, h: 32, depth: 1 });
  }

  /** A glowing packet flies from the inbox to the task board after a real task.created. */
  private packet(ctx: CanvasRenderingContext2D, now: number) {
    const k = (now - this.packetAt) / 1200;
    if (k < 0 || k > 1) return;
    const a = project(INBOX.x, INBOX.y, 0.3);
    const b = project(BOARD.x + 1.6, BOARD.y + 0.4, 1.4);
    const e = k * k * (3 - 2 * k);
    const x = a.x + (b.x - a.x) * e;
    const y = a.y + (b.y - a.y) * e - Math.sin(k * Math.PI) * 60;
    ctx.save();
    ctx.shadowColor = "#22d3ee";
    ctx.shadowBlur = 16;
    ctx.fillStyle = "#a5f3fc";
    ctx.fillRect(Math.round(x) - 4, Math.round(y) - 4, 8, 8);
    ctx.restore();
  }

  private holo(ctx: CanvasRenderingContext2D, s: SceneState, t: number) {
    ctx.save();
    planeX(ctx, HOLO.x, HOLO.y, HOLO.z);
    const w = HOLO.w * 16;
    const h = HOLO.h * 16;
    ctx.fillStyle = "rgba(8,15,32,.82)";
    ctx.fillRect(0, 0, w, h);
    ctx.shadowColor = "rgba(56,189,248,.9)";
    ctx.shadowBlur = 10;
    ctx.strokeStyle = "rgba(56,189,248,.8)";
    ctx.lineWidth = 0.8;
    ctx.strokeRect(0, 0, w, h);
    ctx.shadowBlur = 0;
    ctx.fillStyle = s.connected ? "#f43f5e" : "#64748b";
    ctx.fillRect(4, 4, 3, 3);
    ctx.font = `700 4px ${FONT}`;
    ctx.fillStyle = "#e2e8f0";
    ctx.fillText(s.connected ? "LIVE" : "OFFLINE", 9, 7);
    ctx.font = `700 7px ${FONT}`;
    ctx.fillStyle = "#f8fafc";
    ctx.fillText(truncate(ctx, s.workspaceName.toUpperCase(), w - 8), 4, 15.5);
    ctx.font = `4.5px ${FONT}`;
    ctx.fillStyle = "#7dd3fc";
    ctx.fillText("AMY · NOW", 4, 22.5);
    ctx.fillStyle = "#cbd5e1";
    ctx.fillText(truncate(ctx, s.activity, w - 8), 4, 28.5);
    // scanline shimmer
    const sy = ((t * 10) % h) | 0;
    ctx.fillStyle = "rgba(125,211,252,.08)";
    ctx.fillRect(0, sy, w, 2);
    ctx.restore();
    // support beams
    ctx.strokeStyle = "rgba(56,189,248,.25)";
    ctx.lineWidth = 1;
    for (const x of [HOLO.x + 0.4, HOLO.x + HOLO.w - 0.4]) {
      const a = project(x, HOLO.y, HOLO.z - HOLO.h);
      const b = project(x, HOLO.y, 0);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
  }

  private board(ctx: CanvasRenderingContext2D, s: SceneState) {
    const hover = this.hover === "board";
    // legs
    drawBox(ctx, { x: BOARD.x + 0.15, y: BOARD.y, z: 0, w: 0.12, d: 0.12, h: BOARD.z0 + 0.1 }, { top: "#475569", left: "#334155", right: "#1e293b" });
    drawBox(ctx, { x: BOARD.x + BOARD.w - 0.27, y: BOARD.y, z: 0, w: 0.12, d: 0.12, h: BOARD.z0 + 0.1 }, { top: "#475569", left: "#334155", right: "#1e293b" });
    ctx.save();
    planeX(ctx, BOARD.x, BOARD.y + 0.12, BOARD.z1);
    const w = BOARD.w * 16;
    const h = (BOARD.z1 - BOARD.z0) * 16;
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = hover ? "#7dd3fc" : "rgba(148,163,184,.6)";
    ctx.lineWidth = hover ? 1.2 : 0.7;
    if (hover) {
      ctx.shadowColor = "#38bdf8";
      ctx.shadowBlur = 10;
    }
    ctx.strokeRect(0, 0, w, h);
    ctx.shadowBlur = 0;
    const cols: [string, number, string][] = [
      ["PENDING", s.board.pending, "#fbbf24"],
      ["ACTIVE", s.board.active, "#22d3ee"],
      ["DONE", s.board.done, "#4ade80"],
    ];
    const cw = w / 3;
    cols.forEach(([label, count, color], i) => {
      const x0 = i * cw;
      if (i) {
        ctx.fillStyle = "rgba(148,163,184,.25)";
        ctx.fillRect(x0, 2, 0.4, h - 4);
      }
      ctx.font = `700 2.8px ${FONT}`;
      ctx.fillStyle = "#94a3b8";
      ctx.fillText(label, x0 + 2, 4.5);
      ctx.font = `700 4.5px ${FONT}`;
      ctx.fillStyle = color;
      ctx.fillText(String(count), x0 + cw - 2 - ctx.measureText(String(count)).width, 5);
      const shown = Math.min(count, 8);
      for (let n = 0; n < shown; n += 1) {
        const col = n % 2;
        const row = Math.floor(n / 2);
        ctx.fillStyle = color;
        ctx.globalAlpha = label === "ACTIVE" ? 1 : 0.85;
        ctx.fillRect(x0 + 2 + col * 7.5, 8.5 + row * 5.2, 6, 3.8);
        ctx.globalAlpha = 1;
      }
      if (count > 8) {
        ctx.font = `700 2.8px ${FONT}`;
        ctx.fillStyle = "#94a3b8";
        ctx.fillText(`+${count - 8}`, x0 + 2, h - 2);
      }
    });
    if (s.board.failed) {
      ctx.font = `700 2.8px ${FONT}`;
      ctx.fillStyle = "#f87171";
      ctx.fillText(`FAILED ${s.board.failed}`, w - 22, h - 2);
    }
    ctx.restore();
    const a = project(BOARD.x, BOARD.y, BOARD.z1);
    const b = project(BOARD.x + BOARD.w, BOARD.y, 0);
    this.hits.push({ target: "board", x: a.x, y: a.y - 4, w: b.x - a.x, h: b.y - a.y + 8, depth: BOARD.x + BOARD.y });
  }

  private desk(ctx: CanvasRenderingContext2D, s: SceneState, t: number) {
    const hover = this.hover === "workstation";
    drawBox(ctx, DESK, { top: "#1e293b", left: "#131c2e", right: "#0e1524" }, hover ? "#7dd3fc" : "rgba(148,163,184,.35)");
    drawBox(ctx, KEYBOARD, { top: "#475569", left: "#334155", right: "#273449" });
    // monitor stand + monitor
    drawBox(ctx, { x: 9.62, y: 3.52, z: 0.7, w: 0.14, d: 0.08, h: 0.12 }, { top: "#334155", left: "#1e293b", right: "#172033" });
    drawBox(ctx, MONITOR, { top: "#1e293b", left: "#0b1220", right: "#111a2b" });
    // screen = the left face (facing the chair / viewer)
    const working = s.mode === "working" || s.mode === "thinking";
    ctx.save();
    planeX(ctx, MONITOR.x + 0.06, MONITOR.y + MONITOR.d, MONITOR.z + MONITOR.h - 0.05);
    const w = (MONITOR.w - 0.12) * 16;
    const h = (MONITOR.h - 0.1) * 16;
    ctx.fillStyle = working ? "#0b2a3a" : "#0b1424";
    ctx.fillRect(0, 0, w, h);
    if (working) {
      ctx.shadowColor = "#22d3ee";
      ctx.shadowBlur = 8;
      const lines = 6;
      for (let i = 0; i < lines; i += 1) {
        const len = ((Math.sin(i * 7.3 + Math.floor(t * 4) * 1.7) + 1) / 2) * (w - 4) + 2;
        ctx.fillStyle = i % 3 === 0 ? "#67e8f9" : "#38bdf8";
        ctx.fillRect(1.5, 1.5 + i * 1.4, Math.min(len, w - 3), 0.7);
      }
      if (s.progress !== null) {
        ctx.fillStyle = "rgba(255,255,255,.15)";
        ctx.fillRect(1.5, h - 2, w - 3, 1);
        ctx.fillStyle = "#4ade80";
        ctx.fillRect(1.5, h - 2, ((w - 3) * Math.max(0, Math.min(100, s.progress))) / 100, 1);
      }
    } else {
      ctx.fillStyle = "#1e3a5f";
      ctx.font = `700 3px ${FONT}`;
      ctx.fillText(s.connected ? "AMY" : "NO SIGNAL", 2, h / 2 + 1);
    }
    ctx.restore();
    // desk glow when working
    if (working) {
      const c = project(DESK.x + DESK.w / 2, DESK.y + DESK.d + 0.4, 0);
      const g = ctx.createRadialGradient(c.x, c.y, 0, c.x, c.y, 70);
      g.addColorStop(0, "rgba(34,211,238,.16)");
      g.addColorStop(1, "rgba(34,211,238,0)");
      ctx.fillStyle = g;
      ctx.fillRect(c.x - 70, c.y - 40, 140, 80);
    }
    // a mug
    drawBox(ctx, { x: 10.35, y: 3.55, z: 0.7, w: 0.14, d: 0.14, h: 0.14 }, { top: "#f97316", left: "#ea580c", right: "#c2410c" });
    const b = boxBounds({ ...DESK, h: DESK.h + MONITOR.h + 0.1 });
    this.hits.push({ target: "workstation", ...b, depth: 12.6 });
  }

  private chairBack(ctx: CanvasRenderingContext2D) {
    drawBox(ctx, { x: 9.66, y: 5.1, z: 0, w: 0.1, d: 0.1, h: 0.32 }, { top: "#334155", left: "#1e293b", right: "#172033" });
    drawBox(ctx, CHAIR_BACK, { top: "#3b4a63", left: "#2a3850", right: "#1f2a3d" });
  }

  private stool(ctx: CanvasRenderingContext2D, p: Pt) {
    const z = this.floorZ(p);
    const base = project(p.x, p.y, z);
    const top = project(p.x, p.y, z + 0.45);
    const rx = 11;
    const ry = 5.5;
    ctx.fillStyle = "#0f766e";
    ctx.fillRect(top.x - rx, top.y, rx * 2, base.y - top.y);
    ctx.beginPath();
    ctx.ellipse(base.x, base.y, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#2dd4bf";
    ctx.beginPath();
    ctx.ellipse(top.x, top.y, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#5eead4";
    ctx.fillRect(top.x - 5, top.y - 2, 6, 2);
  }

  private plant(ctx: CanvasRenderingContext2D, p: Pt, t: number) {
    const z = this.floorZ(p);
    drawBox(ctx, { x: p.x - 0.2, y: p.y - 0.2, z, w: 0.4, d: 0.4, h: 0.35 }, { top: "#78350f", left: "#7c2d12", right: "#5b2109" });
    const c = project(p.x, p.y, z + 0.35);
    const sway = this.reduced ? 0 : Math.round(Math.sin(t * 1.3 + p.x) * 1);
    const leaves = [
      [-7, -10, "#15803d"],
      [3, -14, "#16a34a"],
      [-2, -20, "#22c55e"],
      [6, -8, "#15803d"],
      [-9, -4, "#166534"],
    ] as const;
    for (const [dx, dy, color] of leaves) {
      ctx.fillStyle = color;
      ctx.fillRect(c.x + dx + sway, c.y + dy, 7, 7);
    }
  }

  private beacon(ctx: CanvasRenderingContext2D, now: number) {
    const hover = this.hover === "beacon";
    drawBox(ctx, { x: BEACON.x - 0.2, y: BEACON.y - 0.2, z: 0, w: 0.62, d: 0.62, h: 0.12 }, { top: "#1e293b", left: "#131c2e", right: "#0e1524" });
    drawBox(ctx, BEACON, { top: "#64748b", left: "#475569", right: "#334155" }, hover ? "#7dd3fc" : undefined);
    const since = (now - this.beaconAt) / 1000;
    const pulse = since >= 0 && since < 3 ? 1 - since / 3 : 0;
    const top = project(BEACON.x + 0.11, BEACON.y + 0.11, BEACON.h + 0.15);
    const color = pulse > 0 && !this.beaconOk ? "248,113,113" : "74,222,128";
    ctx.save();
    ctx.shadowColor = `rgb(${color})`;
    ctx.shadowBlur = 8 + pulse * 26;
    ctx.fillStyle = `rgba(${color},${0.5 + pulse * 0.5})`;
    ctx.fillRect(top.x - 5, top.y - 5, 10, 10);
    ctx.restore();
    if (pulse > 0) {
      ctx.strokeStyle = `rgba(${color},${pulse})`;
      ctx.lineWidth = 1.5;
      for (const k of [0, 0.5]) {
        const r = ((since + k) % 1.5) * 40;
        ctx.beginPath();
        ctx.ellipse(top.x, top.y, r, r * 0.5, 0, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    const b = boxBounds({ ...BEACON, h: BEACON.h + 0.3 });
    this.hits.push({ target: "beacon", x: b.x - 10, y: b.y - 10, w: b.w + 20, h: b.h + 10, depth: BEACON.x + BEACON.y });
  }

  private agent(ctx: CanvasRenderingContext2D, f: CharacterFrame, t: number) {
    const z = f.seated ? 0.3 : 0;
    const feet = project(f.x, f.y, z);
    const w = SPRITE_W * SCALE;
    const h = SPRITE_H * SCALE;
    const left = Math.round(feet.x - w / 2);
    const topY = Math.round(feet.y - FEET_Y * SCALE);
    // shadow
    if (!f.seated) {
      ctx.fillStyle = "rgba(0,0,0,.45)";
      ctx.beginPath();
      ctx.ellipse(feet.x, feet.y, 16, 7, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    // selection ring
    if (this.hover === "agent") {
      ctx.strokeStyle = "rgba(125,211,252,.9)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(feet.x, project(f.x, f.y, 0).y, 22, 10, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
    const sprite = spriteFor(f.pose);
    if (sprite) {
      ctx.save();
      if (this.hover === "agent") {
        ctx.shadowColor = "rgba(125,211,252,.9)";
        ctx.shadowBlur = 12;
      }
      if (f.mirror) {
        ctx.translate(left + w, topY);
        ctx.scale(-1, 1);
        ctx.drawImage(sprite, 0, 0, w, h);
      } else {
        ctx.drawImage(sprite, left, topY, w, h);
      }
      ctx.restore();
    }
    this.bubble(ctx, f, feet.x, topY, t);
    this.hits.push({ target: "agent", x: left + 6, y: topY, w: w - 12, h: h - 6, depth: 100 });
    this.agentAnchor = { x: feet.x, y: topY - 6 };
  }

  private agentAnchor: Pt = { x: 0, y: 0 };

  private bubble(ctx: CanvasRenderingContext2D, f: CharacterFrame, cx: number, topY: number, t: number) {
    if (!f.bubble) return;
    const x = Math.round(cx + 20);
    const y = Math.round(topY - 8);
    if (f.bubble === "think") {
      ctx.fillStyle = "#e2e8f0";
      ctx.fillRect(x - 10, y + 10, 3, 3);
      ctx.fillRect(x - 5, y + 4, 4, 4);
      ctx.fillStyle = "#f8fafc";
      ctx.fillRect(x, y - 14, 30, 16);
      ctx.fillRect(x - 2, y - 12, 34, 12);
      ctx.fillStyle = "#0f172a";
      const n = Math.floor(t * 3) % 4;
      for (let i = 0; i < 3; i += 1) {
        ctx.globalAlpha = i < n ? 1 : 0.25;
        ctx.fillRect(x + 6 + i * 7, y - 8, 4, 4);
      }
      ctx.globalAlpha = 1;
    } else if (f.bubble === "done") {
      ctx.save();
      ctx.shadowColor = "#4ade80";
      ctx.shadowBlur = 10;
      ctx.fillStyle = "#22c55e";
      ctx.fillRect(x, y - 14, 18, 18);
      ctx.restore();
      ctx.fillStyle = "#f0fdf4";
      // pixel check mark
      for (const [px, py] of [[3, 8], [5, 10], [7, 12], [9, 10], [11, 8], [13, 6]] as const) {
        ctx.fillRect(x + px, y - 14 + py - 2, 2, 2);
      }
      // sparkles
      if (!this.reduced) {
        ctx.fillStyle = "#fde68a";
        for (let i = 0; i < 6; i += 1) {
          const a = t * 2 + (i * Math.PI) / 3;
          ctx.fillRect(Math.round(cx + Math.cos(a) * 30), Math.round(topY + 40 + Math.sin(a) * 16), 3, 3);
        }
      }
    } else if (f.bubble === "error") {
      const on = Math.floor(t * 3) % 2 === 0;
      ctx.fillStyle = on ? "#ef4444" : "#b91c1c";
      ctx.beginPath();
      ctx.moveTo(x + 10, y - 18);
      ctx.lineTo(x + 22, y + 4);
      ctx.lineTo(x - 2, y + 4);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = "#fff";
      ctx.fillRect(x + 9, y - 10, 2, 8);
      ctx.fillRect(x + 9, y, 2, 2);
    }
  }

  private floorZ(p: Pt): number {
    for (const pl of PLATFORMS) {
      const b = pl.box;
      if (p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.d) return b.z + b.h;
    }
    return 0;
  }

  private positionLabels(frame: CharacterFrame) {
    const z = this.camera.zoom;
    const toScreen = (p: Pt) => ({
      x: (p.x - this.camera.x) * z + this.width / 2,
      y: (p.y - this.camera.y) * z + this.height / 2,
    });
    const place = (key: string, p: Pt) => {
      const el = this.labels.get(key);
      if (!el) return;
      const s = toScreen(p);
      el.style.transform = `translate(${Math.round(s.x)}px, ${Math.round(s.y)}px) translate(-50%, -100%)`;
    };
    place("agent", { x: this.agentAnchor.x, y: this.agentAnchor.y - (frame.bubble ? 26 : 0) });
    place("workstation", project(DESK.x + DESK.w / 2, DESK.y, MONITOR.z + MONITOR.h + 0.35));
    place("board", project(BOARD.x + BOARD.w / 2, BOARD.y, BOARD.z1 + 0.3));
  }
}

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v));
}

function truncate(ctx: CanvasRenderingContext2D, text: string, max: number) {
  if (ctx.measureText(text).width <= max) return text;
  let s = text;
  while (s.length > 1 && ctx.measureText(`${s}…`).width > max) s = s.slice(0, -1);
  return `${s}…`;
}

export { HH, HW };
