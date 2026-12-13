/**
 * Pixel office renderer: one <canvas>, a top-down pixel-art office with a
 * desk for AMY (the lead) and one desk per real specialist agent, camera
 * (pan / zoom / reset) and hit-testing.
 *
 * Everything that changes for a reason (people, monitors, task board,
 * inbox printer, publish screen) is driven by `SceneState`, which comes
 * from real agent data. The sky follows the viewer's real clock; plants,
 * clouds and city lights are ambient decoration only.
 */

import type { AgentMode } from "../agentModel";
import { WORKERS, type WorkerId } from "../team";
import { CharacterController, WalkGrid, type CharacterFrame, type Rect, type Spot, type Station } from "./controller";
import { AMY_LOOK, FEET_Y, SPRITE_H, SPRITE_W, shade, spriteFor, type Look } from "./sprites";

export type Target = "agent" | "workstation" | "board" | "inbox" | "beacon" | `worker:${WorkerId}`;

export interface SceneState {
  mode: AgentMode;
  connected: boolean;
  workspaceName: string;
  activity: string;
  progress: number | null;
  /** Specialist AMY is currently running (she goes to stand by that desk). */
  visit: WorkerId | null;
  team: Record<WorkerId, { mode: AgentMode; progress: number | null }>;
  board: { pending: number; active: number; done: number; failed: number };
  receivedSignal: number;
  postSignal: { at: number; ok: boolean } | null;
  published: number;
}

export interface EngineCallbacks {
  onSelect: (target: Target) => void;
  onHover?: (target: Target | null) => void;
  /** false = a fixed view: no drag/pinch/wheel camera moves, so the page scrolls (website hero). */
  moveCamera?: boolean;
}

/* ------------------------------------------------------------------ */
/* World layout (tiles; 1 tile = 32 world px)                          */
/* ------------------------------------------------------------------ */

const T = 32;
const COLS = 30;
const ROWS = 19;
const W = COLS * T;
const H = ROWS * T;
const FLOOR_TOP = 4.5;
const S = 2; // sprite pixel → world px
const FONT = '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace';

interface Desk {
  key: "amy" | WorkerId;
  x: number;
  y: number;
  w: number;
  d: number;
  look: Look;
  station: Station;
  visit: Spot;
}

const DESK_W = 2.4;
const DESK_D = 1.1;

function desk(key: Desk["key"], x: number, y: number, look: Look, board?: Spot): Desk {
  const chair = { x: x + DESK_W / 2, y: y + DESK_D + 0.75, view: "back" as const };
  return {
    key,
    x,
    y,
    w: DESK_W,
    d: DESK_D,
    look,
    station: { chair, stand: { x: x + DESK_W + 0.55, y: chair.y + 0.25, view: "front" }, board },
    visit: { x: x - 0.55, y: chair.y + 0.1, view: "back" },
  };
}

const LOOK = Object.fromEntries(WORKERS.map((w) => [w.id, w.look])) as Record<WorkerId, Look>;
const COLX = [10.6, 15.1, 19.6, 24.1];
const ROW1 = 6.9;
const ROW2 = 12.1;
const BOARD = { x: 27.3, y: 10.25, w: 2.3, h: 1.9 }; // y = base line
const BOARD_SPOT: Spot = { x: 28.45, y: 11.25, view: "back" };

const DESKS: Desk[] = [
  desk("research", COLX[0], ROW1, LOOK.research),
  desk("competitor", COLX[1], ROW1, LOOK.competitor),
  desk("keyword", COLX[2], ROW1, LOOK.keyword),
  desk("amy", COLX[3], ROW1, AMY_LOOK, BOARD_SPOT),
  desk("content", COLX[0], ROW2, LOOK.content),
  desk("creative", COLX[1], ROW2, LOOK.creative),
  desk("linkedin", COLX[2], ROW2, LOOK.linkedin),
  desk("scheduler", COLX[3], ROW2, LOOK.scheduler),
];
const DESK_BY_KEY = Object.fromEntries(DESKS.map((d) => [d.key, d])) as Record<Desk["key"], Desk>;

const PRINTER = { x: 27.4, y: 6.2, w: 1.5, d: 0.8 };
const WALL_SCREEN = { x: 22.9, y: 0.7, w: 3.3, h: 2.4 };
const WINDOWS = { x: 8.6, y: 0.45, w: 14, h: 3.5 };
const CLOCK = { x: 15.6, y: 0.62 };
const TV = { x: 0.8, y: 1.0, w: 3.0, h: 1.9 };

const OBSTACLES: Rect[] = [
  ...DESKS.map((d) => ({ x0: d.x - 0.1, y0: d.y - 0.2, x1: d.x + d.w + 0.1, y1: d.y + d.d + 0.15 })),
  { x0: BOARD.x - 0.1, y0: BOARD.y - 0.5, x1: BOARD.x + BOARD.w + 0.1, y1: BOARD.y + 0.2 },
  { x0: PRINTER.x - 0.1, y0: PRINTER.y - 0.1, x1: PRINTER.x + PRINTER.w + 0.1, y1: PRINTER.y + PRINTER.d + 0.1 },
  { x0: 0, y0: 4.5, x1: 8.5, y1: 19 }, // lounge + kitchen are off-limits for paths
  { x0: 19.6, y0: 15.2, x1: 27.4, y1: 18.2 }, // meeting table
  { x0: 28.5, y0: 13.5, x1: 30, y1: 15.9 }, // vending machine
];

const PLANTS: { x: number; y: number }[] = [
  { x: 9.2, y: 5.4 },
  { x: 29.3, y: 5.3 },
  { x: 29.3, y: 18.1 },
  { x: 9.3, y: 18.2 },
  { x: 17.4, y: 18.3 },
  { x: 19.0, y: 18.2 },
  { x: 22.3, y: 5.2 },
];

interface HitBox {
  target: Target;
  x: number;
  y: number;
  w: number;
  h: number;
  depth: number;
}

/** Deterministic pseudo-random (stable decoration between reloads). */
function rand(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

interface Building {
  x: number;
  w: number;
  h: number;
  color: string;
  lit: boolean[];
}

interface Person {
  key: "amy" | WorkerId;
  look: Look;
  ctl: CharacterController;
  frame: CharacterFrame | null;
  anchor: { x: number; y: number };
}

export class PlaygroundEngine {
  private ctx: CanvasRenderingContext2D | null;
  private people: Person[];
  private state: SceneState | null = null;
  private raf = 0;
  private last = 0;
  private running = false;
  private width = 0;
  private height = 0;
  private dpr = 1;
  private camera = { x: W / 2, y: H / 2, zoom: 1 };
  private goal = { x: W / 2, y: H / 2, zoom: 1 };
  private hover: Target | null = null;
  private hits: HitBox[] = [];
  private labels = new Map<string, HTMLElement>();
  private pointers = new Map<number, { x: number; y: number }>();
  private dragged = 0;
  private pinch = 0;
  private receivedSeen = 0;
  private printAt = -1e9;
  private screenAt = -1e9;
  private screenOk = true;
  private postSeen = 0;
  private reduced = false;
  private staticLayer: HTMLCanvasElement | null = null;
  private buildings: Building[] = [];
  private resizeObserver: ResizeObserver | null = null;
  private cleanup: (() => void)[] = [];
  /** Screen space covered by floating panels; the office is fitted around it. */
  private insets = { left: 0, top: 0, right: 0, bottom: 0 };
  private fitted = true;

  constructor(
    private canvas: HTMLCanvasElement,
    private callbacks: EngineCallbacks
  ) {
    this.ctx = canvas.getContext("2d");
    this.reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    const grid = new WalkGrid(COLS, ROWS, OBSTACLES, FLOOR_TOP + 0.3);
    this.people = DESKS.map((d) => ({
      key: d.key,
      look: d.look,
      ctl: new CharacterController(d.key === "amy" ? "lead" : "worker", d.station, grid),
      frame: null,
      anchor: { x: 0, y: 0 },
    }));
    const r = rand(7);
    let x = WINDOWS.x * T - 10;
    while (x < (WINDOWS.x + WINDOWS.w) * T + 10) {
      const w = 18 + Math.floor(r() * 34);
      const h = 30 + Math.floor(r() * 70);
      this.buildings.push({
        x,
        w,
        h,
        color: ["#2b3a55", "#33435f", "#25324a", "#3b4a66"][Math.floor(r() * 4)],
        lit: Array.from({ length: 40 }, () => r() < 0.45),
      });
      x += w + 2 + Math.floor(r() * 6);
    }
    this.bind();
    this.resize();
    this.resetCamera(true);
    this.start();
  }

  /* ---------------- public API ---------------- */

  setState(next: SceneState) {
    const first = this.state === null;
    this.state = next;
    const now = performance.now();
    for (const p of this.people) {
      if (p.key === "amy") {
        p.ctl.setMode(next.mode);
        p.ctl.setVisit(next.visit ? DESK_BY_KEY[next.visit].visit : null, now);
      } else {
        p.ctl.setMode(next.team[p.key].mode);
      }
    }
    if (first) {
      this.receivedSeen = next.receivedSignal;
    } else if (next.receivedSignal !== this.receivedSeen) {
      this.receivedSeen = next.receivedSignal;
      this.printAt = now;
    }
    if (next.postSignal && next.postSignal.at !== this.postSeen) {
      this.postSeen = next.postSignal.at;
      if (!first) {
        this.screenAt = now;
        this.screenOk = next.postSignal.ok;
      }
    }
  }

  /** DOM element positioned above a world anchor each frame ("agent", "worker:<id>", "board"). */
  setLabel(key: string, el: HTMLElement | null) {
    if (el) this.labels.set(key, el);
    else this.labels.delete(key);
  }

  zoomBy(factor: number) {
    this.goal.zoom = clamp(this.goal.zoom * factor, 0.3, 3);
    this.fitted = false;
  }

  /** Tell the engine which screen edges are covered by panels (px). */
  setInsets(insets: { left: number; top: number; right: number; bottom: number }) {
    this.insets = insets;
    if (this.fitted) this.resetCamera(true);
  }

  resetCamera(immediate = false) {
    const { left, top, right, bottom } = this.insets;
    const aw = Math.max(120, this.width - left - right);
    const ah = Math.max(120, this.height - top - bottom);
    // Narrow screens: frame the work area (desks, board, wall) and leave
    // the lounge to panning.
    const narrow = aw / ah < 1.25;
    const area = narrow ? { x: 9.6 * T, y: 0, w: W - 9.6 * T, h: 14.4 * T } : { x: 0, y: 0, w: W, h: H };
    const zoom = clamp(Math.min(aw / (area.w + 16), ah / (area.h + 16)), 0.3, 2.4);
    const sx = left + aw / 2 - this.width / 2;
    const sy = top + ah / 2 - this.height / 2;
    this.goal = { x: area.x + area.w / 2 - sx / zoom, y: area.y + area.h / 2 - sy / zoom, zoom };
    // Narrow: pin the office top under the panels and show more floor below.
    if (narrow) this.goal.y = (this.height / 2 - top - 4) / zoom;
    this.fitted = true;
    if (immediate) this.camera = { ...this.goal };
  }

  /** Centre the camera on AMY (or a worker). */
  focusAgent(key: "amy" | WorkerId = "amy") {
    const p = this.people.find((x) => x.key === key);
    if (!p) return;
    const zoom = clamp(Math.max(this.goal.zoom, 1.6), 0.3, 3);
    const { left, top, right, bottom } = this.insets;
    const sx = left + (this.width - left - right) / 2 - this.width / 2;
    const sy = top + (this.height - top - bottom) / 2 - this.height / 2;
    this.goal = { x: p.ctl.x * T - sx / zoom, y: p.ctl.y * T - 30 - sy / zoom, zoom };
    this.fitted = false;
  }

  /** Visible mode of a character, after on-screen pacing (for tests / overlays). */
  shownMode(key: "amy" | WorkerId = "amy"): AgentMode {
    return this.people.find((p) => p.key === key)?.ctl.mode ?? "idle";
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
      for (const p of this.people) p.ctl.update(dt, now);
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
    const on = (el: HTMLElement | Document | Window, type: string, fn: (e: never) => void, opts?: AddEventListenerOptions) => {
      el.addEventListener(type, fn as EventListener, opts);
      this.cleanup.push(() => el.removeEventListener(type, fn as EventListener, opts));
    };

    on(document, "visibilitychange", () => (document.hidden ? this.stop() : this.start()));

    if (typeof ResizeObserver !== "undefined") {
      this.resizeObserver = new ResizeObserver(() => {
        this.resize();
        if (this.fitted) this.resetCamera(true);
      });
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
      if (prev && this.callbacks.moveCamera !== false) {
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
          if (this.dragged > 6) this.fitted = false;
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
    if (this.callbacks.moveCamera === false) return;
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

  private toWorld(clientX: number, clientY: number) {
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
    ctx.fillStyle = "#0b0f1a";
    ctx.fillRect(0, 0, this.width, this.height);

    const z = this.camera.zoom;
    ctx.setTransform(
      this.dpr * z,
      0,
      0,
      this.dpr * z,
      this.dpr * (this.width / 2 - this.camera.x * z),
      this.dpr * (this.height / 2 - this.camera.y * z)
    );
    ctx.imageSmoothingEnabled = false;
    this.hits = [];

    const date = new Date();
    this.sky(ctx, date, t);
    if (!this.staticLayer) this.staticLayer = this.buildStatic();
    if (this.staticLayer) ctx.drawImage(this.staticLayer, 0, 0, W, H);
    this.clock(ctx, date);
    this.tv(ctx, s);
    this.wallScreen(ctx, s, now);
    this.nightLight(ctx, date);

    for (const p of this.people) p.frame = p.ctl.frame(now);

    const drawables: { depth: number; draw: () => void }[] = [];
    for (const d of DESKS) {
      const mode = d.key === "amy" ? s.mode : s.team[d.key].mode;
      const progress = d.key === "amy" ? s.progress : s.team[d.key].progress;
      drawables.push({ depth: d.y + d.d, draw: () => this.deskTop(ctx, d, mode, progress, s.connected, t) });
      drawables.push({ depth: d.station.chair.y + 0.02, draw: () => this.chair(ctx, d.station.chair) });
    }
    for (const p of this.people) {
      const f = p.frame!;
      drawables.push({ depth: f.y + (f.seated ? 0.01 : 0), draw: () => this.person(ctx, p, f, t) });
    }
    drawables.push({ depth: BOARD.y, draw: () => this.board(ctx, s) });
    drawables.push({ depth: PRINTER.y + PRINTER.d, draw: () => this.printer(ctx, now) });
    for (const pl of PLANTS) drawables.push({ depth: pl.y, draw: () => this.plant(ctx, pl.x, pl.y, t) });
    drawables.sort((a, b) => a.depth - b.depth).forEach((d) => d.draw());

    for (const p of this.people) this.bubble(ctx, p, t);
    this.deskHits();
    this.positionLabels();
  }

  /* ---- sky, city and time of day (viewer's real clock) ---- */

  private daylight(date: Date): number {
    const h = date.getHours() + date.getMinutes() / 60;
    if (h >= 7.5 && h <= 17) return 1;
    if (h <= 5.5 || h >= 19.5) return 0;
    return h < 12 ? (h - 5.5) / 2 : (19.5 - h) / 2.5;
  }

  private sky(ctx: CanvasRenderingContext2D, date: Date, t: number) {
    const x = WINDOWS.x * T;
    const y = WINDOWS.y * T;
    const w = WINDOWS.w * T;
    const h = WINDOWS.h * T;
    const day = this.daylight(date);
    const mix = (a: string, b: string, k: number) => {
      const pa = parseInt(a.slice(1), 16);
      const pb = parseInt(b.slice(1), 16);
      const ch = (sh: number) => Math.round(((pa >> sh) & 255) * (1 - k) + ((pb >> sh) & 255) * k);
      return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
    };
    const dusk = day > 0 && day < 1 ? 1 - Math.abs(day - 0.5) * 2 : 0;
    const g = ctx.createLinearGradient(0, y, 0, y + h);
    g.addColorStop(0, mix("#0b1430", "#6fb4f0", day));
    g.addColorStop(1, dusk > 0.2 ? mix(mix("#1b2a4a", "#cfe8fb", day), "#f59e6b", dusk * 0.8) : mix("#1b2a4a", "#cfe8fb", day));
    ctx.fillStyle = g;
    ctx.fillRect(x, y, w, h);
    // sun / moon
    if (day > 0.3) {
      ctx.fillStyle = "#fff3b0";
      ctx.fillRect(x + w * 0.82, y + 14, 18, 18);
      ctx.fillStyle = "rgba(255,243,176,.35)";
      ctx.fillRect(x + w * 0.82 - 4, y + 10, 26, 26);
    } else {
      ctx.fillStyle = "#e5e7eb";
      ctx.fillRect(x + w * 0.15, y + 14, 12, 12);
      ctx.fillStyle = mix("#0b1430", "#6fb4f0", day);
      ctx.fillRect(x + w * 0.15 + 4, y + 12, 10, 10);
      ctx.fillStyle = "rgba(255,255,255,.8)";
      const r = rand(3);
      for (let i = 0; i < 40; i += 1) ctx.fillRect(x + r() * w, y + r() * h * 0.5, 1, 1);
    }
    // clouds
    const drift = this.reduced ? 0 : t * 4;
    ctx.fillStyle = day > 0.4 ? "rgba(255,255,255,.9)" : "rgba(148,163,184,.25)";
    for (const [cx, cy, cw] of [[0.1, 18, 46], [0.45, 30, 60], [0.75, 12, 38]] as const) {
      const px = x + ((cx * w + drift) % (w + 80)) - 40;
      ctx.fillRect(px, y + cy, cw, 8);
      ctx.fillRect(px + 8, y + cy - 6, cw - 20, 6);
    }
    // skyline
    const base = y + h;
    for (const b of this.buildings) {
      const top = base - b.h;
      ctx.fillStyle = day > 0.5 ? shade(b.color, 0.25) : b.color;
      ctx.fillRect(b.x, top, b.w, b.h);
      ctx.fillStyle = day > 0.5 ? "rgba(255,255,255,.18)" : "rgba(15,23,42,.6)";
      ctx.fillRect(b.x + b.w - 3, top, 3, b.h);
      let i = 0;
      for (let wy = top + 5; wy < base - 4; wy += 7) {
        for (let wx = b.x + 3; wx < b.x + b.w - 5; wx += 6) {
          const lit = b.lit[i % b.lit.length];
          i += 1;
          ctx.fillStyle = day < 0.5 ? (lit ? "#fcd34d" : "#1e293b") : "rgba(30,58,95,.55)";
          ctx.fillRect(wx, wy, 3, 3);
        }
      }
    }
  }

  /** Warm lamp glow on the floor in the evening. */
  private nightLight(ctx: CanvasRenderingContext2D, date: Date) {
    const night = 1 - this.daylight(date);
    if (night < 0.05) return;
    ctx.fillStyle = `rgba(10,14,40,${0.28 * night})`;
    ctx.fillRect(0, 0, W, H);
  }

  /* ---- static layer (floor, walls, lounge, kitchen) ---- */

  private buildStatic(): HTMLCanvasElement | null {
    const c = document.createElement("canvas");
    c.width = W * 2;
    c.height = H * 2;
    const ctx = c.getContext("2d");
    if (!ctx) return null;
    ctx.scale(2, 2);
    ctx.imageSmoothingEnabled = false;
    const f = (x: number, y: number, w: number, h: number, color: string) => {
      ctx.fillStyle = color;
      ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
    };
    const ft = FLOOR_TOP * T;

    // back wall
    f(0, 0, W, ft, "#2a2f45");
    f(0, ft - 10, W, 10, "#1f2336");
    f(0, ft - 12, W, 2, "#3b4263");
    // window frame (glass area left transparent for the sky)
    const wx = WINDOWS.x * T;
    const wy = WINDOWS.y * T;
    const ww = WINDOWS.w * T;
    const wh = WINDOWS.h * T;
    f(wx - 6, wy - 6, ww + 12, wh + 12, "#151827");
    ctx.clearRect(wx, wy, ww, wh);
    const panes = 6;
    for (let i = 1; i < panes; i += 1) f(wx + (ww / panes) * i - 3, wy, 6, wh, "#151827");
    f(wx, wy + wh * 0.62, ww, 3, "rgba(21,24,39,.9)");
    f(wx - 8, wy + wh + 4, ww + 16, 5, "#3b4263"); // sill

    // TV frame + corkboard + bookshelf on the left wall
    f(TV.x * T - 4, TV.y * T - 4, TV.w * T + 8, TV.h * T + 8, "#0f1220");
    f(TV.x * T + TV.w * T / 2 - 3, (TV.y + TV.h) * T + 4, 6, 10, "#0f1220");
    f(4.3 * T, 1.2 * T, 1.5 * T, 1.1 * T, "#a16207");
    f(4.3 * T + 3, 1.2 * T + 3, 1.5 * T - 6, 1.1 * T - 6, "#d6a86a");
    for (const [nx, ny, col] of [[6, 6, "#fde68a"], [20, 10, "#bfdbfe"], [12, 20, "#fecaca"]] as const) {
      f(4.3 * T + nx, 1.2 * T + ny, 9, 8, col);
    }
    this.bookshelf(f, 6.3 * T, 1.0 * T, 1.6 * T, 3.6 * T);

    // wall screen bezel + elevator
    f(WALL_SCREEN.x * T - 5, WALL_SCREEN.y * T - 5, WALL_SCREEN.w * T + 10, WALL_SCREEN.h * T + 10, "#0f1220");
    const ex = 26.7 * T;
    f(ex, 0.9 * T, 2.8 * T, 3.6 * T - 10, "#4b5574");
    f(ex + 6, 1.3 * T, 2.8 * T - 12, 3.2 * T - 16, "#c7cbd6");
    f(ex + 2.8 * T / 2 - 1, 1.3 * T, 2, 3.2 * T - 16, "#8a90a3");
    for (let i = 0; i < 6; i += 1) f(ex + 10, 1.3 * T + 10 + i * 14, 2.8 * T - 20, 1, "#aeb3c2");
    f(ex + 2.8 * T / 2 - 18, 0.3 * T, 36, 14, "#7f1d1d");
    ctx.fillStyle = "#fecaca";
    ctx.font = `700 8px ${FONT}`;
    ctx.fillText("EXIT", ex + 2.8 * T / 2 - 11, 0.3 * T + 10);

    // floor: warm wooden tiles
    for (let r = Math.floor(FLOOR_TOP); r < ROWS; r += 1) {
      for (let col = 0; col < COLS; col += 1) {
        const y = Math.max(r * T, ft);
        const h = (r + 1) * T - y;
        if (h <= 0) continue;
        const even = (r + col) % 2 === 0;
        f(col * T, y, T, h, even ? "#c9a27a" : "#c39b72");
        f(col * T, y, T, 1, "rgba(120,84,52,.35)");
        f(col * T, y, 1, h, "rgba(120,84,52,.28)");
        f(col * T + 4, y + 8, 10, 1, "rgba(255,255,255,.06)");
      }
    }
    f(0, H - 8, W, 8, "#7c5a3d");
    f(0, ft, W, 3, "rgba(0,0,0,.18)");

    // lounge rug, sofas, table
    f(0.7 * T, 5.3 * T, 7.0 * T, 6.0 * T, "#8f2d2d");
    f(0.7 * T + 6, 5.3 * T + 6, 7.0 * T - 12, 6.0 * T - 12, "#a33a3a");
    f(0.7 * T + 12, 5.3 * T + 12, 7.0 * T - 24, 6.0 * T - 24, "#8f2d2d");
    this.sofa(f, 1.5 * T, 5.4 * T, 5.0 * T, true);
    this.sofa(f, 1.5 * T, 9.6 * T, 5.0 * T, false);
    f(2.7 * T, 7.4 * T, 2.8 * T, 1.3 * T, "#5b3b22");
    f(2.7 * T, 7.4 * T, 2.8 * T, 1.0 * T, "#7a5132");
    f(3.2 * T, 7.6 * T, 22, 14, "#e5e7eb");
    f(4.6 * T, 7.7 * T, 10, 10, "#f97316");
    f(1.0 * T, 7.4 * T, 1.0 * T, 1.3 * T, "#334a7a"); // armchairs
    f(6.2 * T, 7.4 * T, 1.0 * T, 1.3 * T, "#334a7a");

    // glass partitions
    const glass = (x: number, y: number, w: number, h: number) => {
      f(x, y, w, h, "rgba(186,230,253,.28)");
      f(x, y, w, 2, "#1e3a5f");
      f(x, y + h - 2, w, 2, "#1e3a5f");
    };
    glass(8.4 * T, FLOOR_TOP * T, 5, 3.8 * T);
    glass(8.4 * T, 9.9 * T, 5, 2.6 * T);
    glass(0, 12.4 * T, 6.2 * T, 5);
    f(8.4 * T - 1, 12.4 * T - 1, 7, 7, "#1e3a5f");

    // kitchen
    f(0.4 * T, 14.6 * T, 1.3 * T, 3.4 * T, "#e5e7eb"); // fridge
    f(0.4 * T, 14.6 * T, 1.3 * T, 3, "#f8fafc");
    f(0.4 * T, 16.0 * T, 1.3 * T, 2, "#cbd5e1");
    f(1.4 * T, 15.0 * T, 3, 14, "#94a3b8");
    f(2.0 * T, 16.5 * T, 4.6 * T, 1.5 * T, "#8b5e3c"); // counter
    f(2.0 * T, 16.5 * T, 4.6 * T, 0.6 * T, "#a87449");
    f(2.3 * T, 16.0 * T, 26, 18, "#1f2937"); // coffee machine
    f(2.3 * T + 6, 16.0 * T + 4, 6, 4, "#ef4444");
    f(4.0 * T, 16.1 * T, 30, 16, "#334155"); // microwave
    f(4.0 * T + 4, 16.1 * T + 4, 18, 9, "#0f172a");
    for (let i = 0; i < 4; i += 1) f(5.4 * T + i * 7, 16.15 * T, 5, 10, ["#22c55e", "#eab308", "#ef4444", "#3b82f6"][i]);
    f(7.0 * T, 14.2 * T, 0.6 * T, 0.6 * T, "#93c5fd"); // water cooler
    f(7.0 * T, 14.8 * T, 0.6 * T, 0.9 * T, "#e2e8f0");
    f(2.6 * T, 13.4 * T, 3.0 * T, 1.0 * T, "#6b4426"); // table
    f(2.6 * T, 13.4 * T, 3.0 * T, 0.8 * T, "#8b5a33");
    f(0.6 * T, 17.9 * T, 18, 14, "#374151"); // bin
    this.bookshelf(f, 0.2 * T, 12.9 * T, 1.2 * T, 1.5 * T);

    // meeting corner: rug, table, chairs, laptops
    f(19.4 * T, 15.0 * T, 8.2 * T, 3.3 * T, "#2d4a6b");
    f(19.4 * T + 5, 15.0 * T + 5, 8.2 * T - 10, 3.3 * T - 10, "#35587e");
    for (let i = 0; i < 4; i += 1) {
      const cx = (20.6 + i * 1.8) * T;
      f(cx, 15.25 * T, 22, 14, "#1f2937"); // chairs above
      f(cx, 17.55 * T, 22, 14, "#1f2937"); // chairs below
      f(cx + 2, 17.55 * T + 2, 18, 3, "#374151");
    }
    f(20.2 * T, 15.8 * T, 7.0 * T, 1.7 * T, "#5b3a22");
    f(20.2 * T, 15.8 * T, 7.0 * T, 1.4 * T, "#7c5230");
    f(20.2 * T, 15.8 * T, 7.0 * T, 2, "rgba(255,255,255,.12)");
    f(21.0 * T, 16.1 * T, 20, 13, "#9ca3af"); // laptop
    f(21.0 * T + 2, 16.1 * T + 2, 16, 8, "#1e3a5f");
    f(24.6 * T, 16.0 * T, 14, 18, "#f8fafc"); // notes
    f(24.6 * T + 3, 16.0 * T + 4, 8, 1, "#94a3b8");
    f(24.6 * T + 3, 16.0 * T + 8, 8, 1, "#94a3b8");
    f(26.0 * T, 16.15 * T, 8, 12, "#93c5fd"); // water jug
    f(22.8 * T, 16.3 * T, 7, 7, "#f97316"); // mugs
    f(23.4 * T, 16.4 * T, 7, 7, "#22c55e");
    // vending machine
    f(28.6 * T, 13.6 * T, 1.1 * T, 2.2 * T, "#b91c1c");
    f(28.6 * T + 4, 13.6 * T + 6, 1.1 * T - 8, 1.2 * T, "#0f172a");
    for (let r2 = 0; r2 < 3; r2 += 1)
      for (let c2 = 0; c2 < 3; c2 += 1) f(28.6 * T + 7 + c2 * 8, 13.6 * T + 10 + r2 * 11, 5, 6, ["#fde047", "#60a5fa", "#4ade80"][(r2 + c2) % 3]);
    f(28.6 * T + 6, 15.3 * T, 1.1 * T - 12, 6, "#111827");

    // aisle rug in front of the lead desk / board
    f(26.9 * T, 11.0 * T, 2.9 * T, 0.9 * T, "rgba(30,58,95,.25)");
    return c;
  }

  private bookshelf(f: (x: number, y: number, w: number, h: number, c: string) => void, x: number, y: number, w: number, h: number) {
    f(x, y, w, h, "#6b4426");
    f(x + 3, y + 3, w - 6, h - 6, "#3b2414");
    const shelves = Math.max(2, Math.floor(h / 22));
    const colors = ["#ef4444", "#3b82f6", "#22c55e", "#eab308", "#a855f7", "#f97316"];
    for (let s = 0; s < shelves; s += 1) {
      const sy = y + 3 + ((h - 6) / shelves) * (s + 1) - 3;
      f(x + 3, sy, w - 6, 3, "#6b4426");
      for (let b = 0; b < Math.floor((w - 10) / 5); b += 1) {
        const bh = 9 + ((b * 7 + s * 3) % 5);
        f(x + 5 + b * 5, sy - bh, 4, bh, colors[(b + s * 2) % colors.length]);
      }
    }
  }

  private sofa(f: (x: number, y: number, w: number, h: number, c: string) => void, x: number, y: number, w: number, backTop: boolean) {
    const h = 1.0 * T;
    f(x, y, w, h, "#2f4f86");
    f(x, backTop ? y : y + h - 10, w, 10, "#24406e");
    f(x - 8, y + 2, 10, h - 4, "#24406e");
    f(x + w - 2, y + 2, 10, h - 4, "#24406e");
    for (let i = 1; i < 3; i += 1) f(x + (w / 3) * i, y + (backTop ? 10 : 0), 1, h - 10, "#1e3a63");
  }

  /* ---- dynamic wall items ---- */

  private clock(ctx: CanvasRenderingContext2D, date: Date) {
    const cx = CLOCK.x * T;
    const cy = CLOCK.y * T + 6;
    ctx.fillStyle = "#151827";
    ctx.beginPath();
    ctx.arc(cx, cy, 15, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#f8fafc";
    ctx.beginPath();
    ctx.arc(cx, cy, 12, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#0f172a";
    for (let i = 0; i < 12; i += 1) {
      const a = (i / 12) * Math.PI * 2;
      ctx.fillRect(cx + Math.sin(a) * 10 - 0.5, cy - Math.cos(a) * 10 - 0.5, 1, 1);
    }
    const hand = (angle: number, len: number, width: number) => {
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = width;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.sin(angle) * len, cy - Math.cos(angle) * len);
      ctx.stroke();
    };
    const m = date.getMinutes() + date.getSeconds() / 60;
    hand((((date.getHours() % 12) + m / 60) / 12) * Math.PI * 2, 6, 2);
    hand((m / 60) * Math.PI * 2, 9, 1.2);
  }

  /** Left wall TV: the real task counts as a small bar chart. */
  private tv(ctx: CanvasRenderingContext2D, s: SceneState) {
    const x = TV.x * T;
    const y = TV.y * T;
    const w = TV.w * T;
    const h = TV.h * T;
    ctx.fillStyle = "#0b1b2b";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#67e8f9";
    ctx.font = `700 7px ${FONT}`;
    ctx.fillText("TASKS", x + 5, y + 10);
    const bars: [number, string][] = [
      [s.board.pending, "#fbbf24"],
      [s.board.active, "#22d3ee"],
      [s.board.done, "#4ade80"],
      [s.board.failed, "#f87171"],
    ];
    const max = Math.max(1, ...bars.map((b) => b[0]));
    bars.forEach(([v, c], i) => {
      const bh = Math.max(1, Math.round(((h - 22) * v) / max));
      ctx.fillStyle = c;
      ctx.fillRect(x + 8 + i * 22, y + h - 6 - bh, 14, bh);
      ctx.fillStyle = "#cbd5e1";
      ctx.font = `6px ${FONT}`;
      ctx.fillText(String(v), x + 10 + i * 22, y + h - 8 - bh);
    });
  }

  /** Wall screen: LinkedIn publishing — lights up on real post.* events. */
  private wallScreen(ctx: CanvasRenderingContext2D, s: SceneState, now: number) {
    const x = WALL_SCREEN.x * T;
    const y = WALL_SCREEN.y * T;
    const w = WALL_SCREEN.w * T;
    const h = WALL_SCREEN.h * T;
    const since = (now - this.screenAt) / 1000;
    const pulse = since >= 0 && since < 4 ? 1 - since / 4 : 0;
    const color = pulse > 0 && !this.screenOk ? "#ef4444" : "#0a66c2";
    ctx.fillStyle = "#07111f";
    ctx.fillRect(x, y, w, h);
    ctx.save();
    if (pulse > 0) {
      ctx.shadowColor = color;
      ctx.shadowBlur = 20 * pulse;
    }
    ctx.fillStyle = color;
    ctx.fillRect(x + 6, y + 6, 20, 20);
    ctx.restore();
    ctx.fillStyle = "#fff";
    ctx.font = `700 13px ${FONT}`;
    ctx.fillText("in", x + 8, y + 21);
    ctx.font = `700 7px ${FONT}`;
    ctx.fillStyle = "#93c5fd";
    ctx.fillText("PUBLISHING", x + 32, y + 13);
    ctx.fillStyle = s.connected ? "#4ade80" : "#94a3b8";
    ctx.fillText(s.connected ? "● LIVE" : "● OFFLINE", x + 32, y + 23);
    ctx.fillStyle = "#e2e8f0";
    ctx.font = `700 9px ${FONT}`;
    const msg = pulse > 0 ? (this.screenOk ? "POST PUBLISHED" : "PUBLISH FAILED") : `SESSION: ${s.published} POSTED`;
    ctx.fillText(msg, x + 8, y + h - 14);
    if (pulse > 0) {
      ctx.fillStyle = `rgba(255,255,255,${0.25 * pulse})`;
      ctx.fillRect(x, y, w, h);
    }
    this.hits.push({ target: "beacon", x, y, w, h, depth: 0 });
  }

  /* ---- furniture with live state ---- */

  private deskTop(
    ctx: CanvasRenderingContext2D,
    d: Desk,
    mode: AgentMode,
    progress: number | null,
    connected: boolean,
    t: number
  ) {
    const x = d.x * T;
    const y = d.y * T;
    const w = d.w * T;
    const h = d.d * T;
    const lead = d.key === "amy";
    const hoverKey: Target = d.key === "amy" ? "workstation" : (`worker:${d.key}` as Target);
    const hover = this.hover === hoverKey;
    // cabinet on the left
    ctx.fillStyle = "#9ca3af";
    ctx.fillRect(x - 10, y + 4, 12, h + 6);
    ctx.fillStyle = "#6b7280";
    ctx.fillRect(x - 10, y + 14, 12, 1);
    ctx.fillRect(x - 10, y + 26, 12, 1);
    // desk body
    ctx.fillStyle = lead ? "#5b3a22" : "#7a4a26";
    ctx.fillRect(x, y + h - 2, w, 12);
    ctx.fillStyle = lead ? "#7c5230" : "#a0663a";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "rgba(255,255,255,.12)";
    ctx.fillRect(x, y, w, 2);
    if (hover) {
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(x - 1, y - 1, w + 2, h + 12);
    }
    // keyboard, mug, papers
    ctx.fillStyle = "#e5e7eb";
    ctx.fillRect(x + w / 2 - 12, y + h - 10, 24, 5);
    ctx.fillStyle = "#94a3b8";
    ctx.fillRect(x + w / 2 - 11, y + h - 9, 22, 1);
    ctx.fillStyle = "#f8fafc";
    ctx.fillRect(x + 5, y + 8, 12, 14);
    ctx.fillStyle = "#cbd5e1";
    ctx.fillRect(x + 7, y + 11, 8, 1);
    ctx.fillRect(x + 7, y + 14, 8, 1);
    ctx.fillStyle = lead ? "#facc15" : "#f97316";
    ctx.fillRect(x + w - 14, y + 10, 7, 8);
    // monitor(s)
    const screens = lead ? [x + w / 2 - 34, x + w / 2 + 2] : [x + w / 2 - 16];
    for (const sx of screens) this.monitor(ctx, sx, y - 12, mode, progress, connected, t, lead);
    if (lead) {
      ctx.fillStyle = "#1e293b";
      ctx.fillRect(x + w - 30, y + h - 2, 26, 9);
      ctx.fillStyle = "#fde047";
      ctx.font = `700 6px ${FONT}`;
      ctx.fillText("LEAD", x + w - 26, y + h + 5);
    }
    // a warm lamp glow when working
    if (mode === "working") {
      const g = ctx.createRadialGradient(x + w / 2, y + h / 2, 0, x + w / 2, y + h / 2, 70);
      g.addColorStop(0, "rgba(253,230,138,.22)");
      g.addColorStop(1, "rgba(253,230,138,0)");
      ctx.fillStyle = g;
      ctx.fillRect(x - 40, y - 40, w + 80, h + 80);
    }
  }

  private monitor(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    mode: AgentMode,
    progress: number | null,
    connected: boolean,
    t: number,
    lead: boolean
  ) {
    const w = 32;
    const h = 22;
    ctx.fillStyle = "#1f2937";
    ctx.fillRect(x + w / 2 - 3, y + h, 6, 6);
    ctx.fillRect(x + w / 2 - 8, y + h + 5, 16, 2);
    ctx.fillStyle = "#111827";
    ctx.fillRect(x, y, w, h);
    const sx = x + 2;
    const sy = y + 2;
    const sw = w - 4;
    const sh = h - 4;
    if (!connected) {
      ctx.fillStyle = "#1f2937";
      ctx.fillRect(sx, sy, sw, sh);
      return;
    }
    switch (mode) {
      case "working":
      case "thinking": {
        ctx.fillStyle = mode === "thinking" ? "#1e1b4b" : "#0b2a3a";
        ctx.fillRect(sx, sy, sw, sh);
        const lines = 5;
        const scroll = this.reduced ? 0 : Math.floor(t * 4);
        for (let i = 0; i < lines; i += 1) {
          const len = ((Math.sin((i + scroll) * 7.3) + 1) / 2) * (sw - 6) + 4;
          ctx.fillStyle = (i + scroll) % 3 === 0 ? "#67e8f9" : mode === "thinking" ? "#a5b4fc" : "#38bdf8";
          ctx.fillRect(sx + 2, sy + 2 + i * 2.6, Math.min(len, sw - 4), 1.4);
        }
        if (progress !== null && mode === "working") {
          ctx.fillStyle = "rgba(255,255,255,.18)";
          ctx.fillRect(sx + 2, sy + sh - 3, sw - 4, 2);
          ctx.fillStyle = "#4ade80";
          ctx.fillRect(sx + 2, sy + sh - 3, ((sw - 4) * clamp(progress, 0, 100)) / 100, 2);
        }
        break;
      }
      case "completed":
        ctx.fillStyle = "#14532d";
        ctx.fillRect(sx, sy, sw, sh);
        ctx.fillStyle = "#4ade80";
        for (const [px, py] of [[9, 9], [11, 11], [13, 13], [15, 11], [17, 9], [19, 7]] as const) {
          ctx.fillRect(sx + px, sy + py - 3, 2, 2);
        }
        break;
      case "error":
        ctx.fillStyle = Math.floor(t * 3) % 2 === 0 ? "#7f1d1d" : "#991b1b";
        ctx.fillRect(sx, sy, sw, sh);
        ctx.fillStyle = "#fecaca";
        ctx.fillRect(sx + sw / 2 - 1, sy + 3, 2, 7);
        ctx.fillRect(sx + sw / 2 - 1, sy + 12, 2, 2);
        break;
      default:
        // idle: dim desktop
        ctx.fillStyle = lead ? "#1e3a5f" : "#16243a";
        ctx.fillRect(sx, sy, sw, sh);
        ctx.fillStyle = "rgba(147,197,253,.35)";
        ctx.fillRect(sx + 2, sy + 2, 5, 4);
        ctx.fillRect(sx + 2, sy + 8, 5, 4);
    }
  }

  private chair(ctx: CanvasRenderingContext2D, spot: Spot) {
    const x = spot.x * T;
    const y = spot.y * T;
    ctx.fillStyle = "#111827";
    ctx.fillRect(x - 12, y + 4, 24, 4); // base
    ctx.fillRect(x - 2, y - 2, 4, 8);
    ctx.fillStyle = "#1f2937";
    ctx.fillRect(x - 13, y - 14, 26, 14); // seat back (we see it from behind)
    ctx.fillStyle = "#374151";
    ctx.fillRect(x - 11, y - 13, 22, 3);
    ctx.fillStyle = "#0b0f19";
    ctx.fillRect(x - 13, y + 8, 4, 3);
    ctx.fillRect(x + 9, y + 8, 4, 3);
  }

  /** Kanban board on a stand: sticky notes are the real task counts. */
  private board(ctx: CanvasRenderingContext2D, s: SceneState) {
    const x = BOARD.x * T;
    const base = BOARD.y * T;
    const w = BOARD.w * T;
    const h = BOARD.h * T;
    const y = base - h;
    const hover = this.hover === "board";
    ctx.fillStyle = "#4b5563";
    ctx.fillRect(x + 6, base - 8, 3, 12);
    ctx.fillRect(x + w - 9, base - 8, 3, 12);
    ctx.fillStyle = "#9ca3af";
    ctx.fillRect(x - 2, y - 2, w + 4, h - 6);
    ctx.fillStyle = "#f8fafc";
    ctx.fillRect(x + 1, y + 1, w - 2, h - 12);
    if (hover) {
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(x - 3, y - 3, w + 6, h - 4);
    }
    const cols: [string, number, string][] = [
      ["TODO", s.board.pending, "#fde047"],
      ["DOING", s.board.active, "#67e8f9"],
      ["DONE", s.board.done, "#86efac"],
    ];
    const cw = (w - 2) / 3;
    cols.forEach(([label, count, color], i) => {
      const cx = x + 1 + i * cw;
      if (i) {
        ctx.fillStyle = "#cbd5e1";
        ctx.fillRect(cx, y + 3, 1, h - 16);
      }
      ctx.fillStyle = "#334155";
      ctx.font = `700 5px ${FONT}`;
      ctx.fillText(label, cx + 2, y + 8);
      ctx.fillText(String(count), cx + cw - 7, y + 8);
      const shown = Math.min(count, 6);
      for (let n = 0; n < shown; n += 1) {
        ctx.fillStyle = color;
        ctx.fillRect(cx + 3 + (n % 2) * 11, y + 11 + Math.floor(n / 2) * 10, 9, 8);
        ctx.fillStyle = "rgba(0,0,0,.15)";
        ctx.fillRect(cx + 3 + (n % 2) * 11, y + 17 + Math.floor(n / 2) * 10, 9, 2);
      }
    });
    if (s.board.failed) {
      ctx.fillStyle = "#dc2626";
      ctx.font = `700 5px ${FONT}`;
      ctx.fillText(`FAILED ${s.board.failed}`, x + 3, y + h - 14);
    }
    this.hits.push({ target: "board", x: x - 2, y: y - 2, w: w + 4, h: h + 4, depth: BOARD.y });
  }

  /** Inbox printer next to AMY: prints a page on every real task.created. */
  private printer(ctx: CanvasRenderingContext2D, now: number) {
    const x = PRINTER.x * T;
    const y = PRINTER.y * T;
    const w = PRINTER.w * T;
    const h = PRINTER.d * T;
    const hover = this.hover === "inbox";
    ctx.fillStyle = "#6b4426";
    ctx.fillRect(x, y + h - 2, w, 10);
    ctx.fillStyle = "#8b5a33";
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#e5e7eb";
    ctx.fillRect(x + 8, y - 6, w - 16, 18);
    ctx.fillStyle = "#9ca3af";
    ctx.fillRect(x + 8, y + 6, w - 16, 3);
    const since = (now - this.printAt) / 1000;
    const printing = since >= 0 && since < 2.5;
    ctx.fillStyle = printing && Math.floor(since * 6) % 2 === 0 ? "#22c55e" : "#166534";
    ctx.fillRect(x + w - 14, y - 3, 3, 3);
    if (printing) {
      const out = Math.min(1, since / 1.2) * 14;
      ctx.fillStyle = "#f8fafc";
      ctx.fillRect(x + 14, y + 8, w - 28, out);
      ctx.fillStyle = "#94a3b8";
      for (let i = 0; i < out / 4; i += 1) ctx.fillRect(x + 17, y + 10 + i * 4, w - 36, 1);
    }
    if (hover) {
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 1.5;
      ctx.strokeRect(x - 1, y - 7, w + 2, h + 16);
    }
    this.hits.push({ target: "inbox", x, y: y - 8, w, h: h + 18, depth: PRINTER.y });
  }

  private plant(ctx: CanvasRenderingContext2D, px: number, py: number, t: number) {
    const x = px * T;
    const y = py * T;
    ctx.fillStyle = "#9a3412";
    ctx.fillRect(x - 8, y - 10, 16, 12);
    ctx.fillStyle = "#7c2d12";
    ctx.fillRect(x - 8, y - 10, 16, 3);
    const sway = this.reduced ? 0 : Math.round(Math.sin(t * 1.2 + px) * 1);
    const leaves = [
      [-10, -20, "#15803d"],
      [2, -26, "#16a34a"],
      [-4, -32, "#22c55e"],
      [6, -18, "#15803d"],
      [-12, -12, "#166534"],
    ] as const;
    for (const [dx, dy, color] of leaves) {
      ctx.fillStyle = color;
      ctx.fillRect(x + dx + sway, y + dy, 8, 8);
    }
  }

  /* ---- people ---- */

  private person(ctx: CanvasRenderingContext2D, p: Person, f: CharacterFrame, t: number) {
    const fx = f.x * T;
    const fy = f.y * T;
    const w = SPRITE_W * S;
    const h = SPRITE_H * S;
    const left = Math.round(fx - w / 2);
    // Seated: hips (sprite row 18) on the seat; standing: feet on the floor.
    const topY = Math.round(f.seated ? fy - 26 - 18 * S + 10 : fy - FEET_Y * S);
    const key: Target = p.key === "amy" ? "agent" : (`worker:${p.key}` as Target);
    const hover = this.hover === key;
    if (!f.seated) {
      ctx.fillStyle = "rgba(0,0,0,.25)";
      ctx.beginPath();
      ctx.ellipse(fx, fy, 13, 5, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    if (hover) {
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(fx, f.seated ? fy - 8 : fy, 18, 7, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
    const sprite = spriteFor(f.pose, p.look);
    if (sprite) {
      ctx.save();
      if (f.mirror) {
        ctx.translate(left + w, topY);
        ctx.scale(-1, 1);
        ctx.drawImage(sprite, 0, 0, w, h);
      } else {
        ctx.drawImage(sprite, left, topY, w, h);
      }
      ctx.restore();
    }
    // Seated people sit inside the chair: redraw the chair back over the legs.
    if (f.seated) {
      ctx.fillStyle = "#1f2937";
      ctx.fillRect(fx - 13, fy - 14, 26, 14);
      ctx.fillStyle = "#374151";
      ctx.fillRect(fx - 11, fy - 13, 22, 3);
    }
    void t;
    p.anchor = { x: fx, y: topY + 2 };
    this.hits.push({ target: key, x: left + 6, y: topY, w: w - 12, h: (f.seated ? fy - topY : h - 6), depth: 100 + f.y });
  }

  private bubble(ctx: CanvasRenderingContext2D, p: Person, t: number) {
    const f = p.frame;
    if (!f?.bubble) return;
    const x = Math.round(p.anchor.x + 14);
    const y = Math.round(p.anchor.y - 6);
    const box = (w: number, h: number, bg: string) => {
      ctx.fillStyle = "#1a1020";
      ctx.fillRect(x - 1, y - h - 1, w + 2, h + 2);
      ctx.fillStyle = bg;
      ctx.fillRect(x, y - h, w, h);
      ctx.fillStyle = "#1a1020";
      ctx.fillRect(x + 2, y + 1, 3, 3);
      ctx.fillStyle = bg;
      ctx.fillRect(x + 2, y, 2, 2);
    };
    ctx.font = `700 9px ${FONT}`;
    switch (f.bubble) {
      case "think":
        box(13, 13, "#f8fafc");
        ctx.fillStyle = "#ca8a04";
        ctx.fillText("?", x + 3.5, y - 3);
        break;
      case "type": {
        box(17, 9, "#f8fafc");
        const n = Math.floor(t * 3) % 4;
        ctx.fillStyle = "#0f172a";
        for (let i = 0; i < 3; i += 1) {
          ctx.globalAlpha = i < n ? 1 : 0.25;
          ctx.fillRect(x + 3 + i * 4, y - 5, 2, 2);
        }
        ctx.globalAlpha = 1;
        break;
      }
      case "done":
        box(13, 13, "#22c55e");
        ctx.fillStyle = "#f0fdf4";
        for (const [px, py] of [[3, 7], [4, 8], [5, 9], [7, 7], [8, 6], [9, 5]] as const) ctx.fillRect(x + px, y - 13 + py, 2, 2);
        break;
      case "error":
        box(13, 13, Math.floor(t * 3) % 2 === 0 ? "#ef4444" : "#b91c1c");
        ctx.fillStyle = "#fff";
        ctx.fillRect(x + 5.5, y - 11, 2, 6);
        ctx.fillRect(x + 5.5, y - 4, 2, 2);
        break;
      case "sleep": {
        const k = this.reduced ? 0 : (t * 0.8) % 1;
        ctx.fillStyle = `rgba(226,232,240,${1 - k})`;
        ctx.font = `700 7px ${FONT}`;
        ctx.fillText("z", x, y - 2 - k * 6);
        ctx.font = `700 9px ${FONT}`;
        ctx.fillText("Z", x + 5, y - 9 - k * 6);
        break;
      }
    }
  }

  private deskHits() {
    for (const d of DESKS) {
      const target: Target = d.key === "amy" ? "workstation" : (`worker:${d.key}` as Target);
      this.hits.push({ target, x: d.x * T - 10, y: d.y * T - 14, w: d.w * T + 10, h: d.d * T + 24, depth: d.y });
    }
  }

  private positionLabels() {
    const z = this.camera.zoom;
    const place = (key: string, x: number, y: number) => {
      const el = this.labels.get(key);
      if (!el) return;
      const sx = (x - this.camera.x) * z + this.width / 2;
      const sy = (y - this.camera.y) * z + this.height / 2;
      const k = clamp(z / 1.05, 0.6, 1.15);
      el.style.transform = `translate(${Math.round(sx)}px, ${Math.round(sy)}px) translate(-50%, -100%) scale(${k.toFixed(2)})`;
    };
    for (const p of this.people) {
      const lift = p.frame?.bubble && p.frame.bubble !== "sleep" ? 18 : 2;
      place(p.key === "amy" ? "agent" : `worker:${p.key}`, p.anchor.x, p.anchor.y - lift);
    }
    place("board", (BOARD.x + BOARD.w / 2) * T, (BOARD.y - BOARD.h) * T - 6);
  }
}

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v));
}
