/**
 * Moves one office character in response to its real mode.
 *
 * Modes come from the live model (real events). The controller only
 * decides *how* to show each one: where to stand or sit, how to walk
 * there (grid path around the furniture), and a minimum time on screen
 * so a fast step is still visible. It never invents a mode on its own.
 */

import type { AgentMode } from "../agentModel";
import type { Arms, Eyes, Pose, View } from "./sprites";

export interface Spot {
  x: number;
  y: number;
  view: View;
}

export interface Rect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Station {
  /** Where the character sits (chair, facing the desk = back view). */
  chair: Spot;
  /** Standing spot next to the desk (celebrate / error). */
  stand: Spot;
  /** Lead only: in front of the task board. */
  board?: Spot;
}

/** Minimum time (ms) a mode stays on screen before the next one plays. */
export const MIN_DWELL: Record<AgentMode, number> = {
  idle: 0,
  thinking: 1400,
  working: 1800,
  completed: 2200,
  error: 0,
};

/** After this long idle (ms) a seated worker dozes off ("zZ"). */
export const DOZE_AFTER = 60_000;

const SPEED = 4.6; // tiles per second
const CELL = 0.5; // path grid resolution in tiles

interface Pt {
  x: number;
  y: number;
}

/** Walkable grid for path finding. */
export class WalkGrid {
  readonly cols: number;
  readonly rows: number;
  private blocked: Uint8Array;

  constructor(
    width: number,
    height: number,
    obstacles: readonly Rect[],
    private floorTop: number
  ) {
    this.cols = Math.ceil(width / CELL);
    this.rows = Math.ceil(height / CELL);
    this.blocked = new Uint8Array(this.cols * this.rows);
    for (let r = 0; r < this.rows; r += 1) {
      for (let c = 0; c < this.cols; c += 1) {
        const x = (c + 0.5) * CELL;
        const y = (r + 0.5) * CELL;
        const hit = y < floorTop || obstacles.some((o) => x > o.x0 && x < o.x1 && y > o.y0 && y < o.y1);
        this.blocked[r * this.cols + c] = hit ? 1 : 0;
      }
    }
  }

  private cell(p: Pt) {
    return {
      c: Math.max(0, Math.min(this.cols - 1, Math.floor(p.x / CELL))),
      r: Math.max(0, Math.min(this.rows - 1, Math.floor(p.y / CELL))),
    };
  }

  isBlocked(p: Pt): boolean {
    const { c, r } = this.cell(p);
    return this.blocked[r * this.cols + c] === 1;
  }

  /** Breadth-first path (4-neighbour), simplified to its corners. */
  path(from: Pt, to: Pt): Pt[] {
    const s = this.cell(from);
    const g = this.cell(to);
    const start = s.r * this.cols + s.c;
    const goal = g.r * this.cols + g.c;
    if (start === goal) return [to];
    const prev = new Int32Array(this.cols * this.rows).fill(-1);
    prev[start] = start;
    const queue = [start];
    for (let i = 0; i < queue.length; i += 1) {
      const cur = queue[i];
      if (cur === goal) break;
      const r = Math.floor(cur / this.cols);
      const c = cur % this.cols;
      for (const [dc, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
        const nc = c + dc;
        const nr = r + dr;
        if (nc < 0 || nr < 0 || nc >= this.cols || nr >= this.rows) continue;
        const n = nr * this.cols + nc;
        if (prev[n] !== -1) continue;
        // Start and goal cells may sit inside furniture (chairs tuck under desks).
        if (this.blocked[n] && n !== goal) continue;
        prev[n] = cur;
        queue.push(n);
      }
    }
    if (prev[goal] === -1) return [to]; // unreachable: walk straight
    const cells: number[] = [];
    for (let n = goal; n !== start; n = prev[n]) cells.push(n);
    cells.reverse();
    const pts = cells.map((n) => ({ x: ((n % this.cols) + 0.5) * CELL, y: (Math.floor(n / this.cols) + 0.5) * CELL }));
    pts[pts.length - 1] = to;
    // Keep only the corners.
    const out: Pt[] = [];
    for (let i = 0; i < pts.length; i += 1) {
      const a = i > 0 ? pts[i - 1] : from;
      const b = pts[i];
      const c = pts[i + 1];
      if (!c) {
        out.push(b);
        break;
      }
      const sameX = Math.abs(a.x - b.x) < 1e-6 && Math.abs(b.x - c.x) < 1e-6;
      const sameY = Math.abs(a.y - b.y) < 1e-6 && Math.abs(b.y - c.y) < 1e-6;
      if (!sameX && !sameY) out.push(b);
    }
    return out;
  }
}

/** Facing for a step: up = back view, otherwise front (mirrored when going left). */
export function facing(dx: number, dy: number): { view: View; mirror: boolean } {
  if (Math.abs(dy) > Math.abs(dx)) return { view: dy < 0 ? "back" : "front", mirror: false };
  return { view: "front", mirror: dx < 0 };
}

export interface CharacterFrame {
  x: number;
  y: number;
  seated: boolean;
  mirror: boolean;
  pose: Pose;
  /** What is visibly happening (for overlays/effects). */
  shown: AgentMode;
  walking: boolean;
  bubble: "think" | "type" | "done" | "error" | "sleep" | null;
}

export type Role = "lead" | "worker";

export class CharacterController {
  x: number;
  y: number;
  private view: View = "back";
  private mirror = false;
  private shown: AgentMode = "idle";
  private queue: AgentMode[] = [];
  private lastQueued: AgentMode = "idle";
  private path: Pt[] = [];
  private seated = true;
  private arrivedAt = 0;
  private target: Spot | null = null;
  private walkDist = 0;
  private visit: Spot | null = null;
  /** When the character last had something real to do (for dozing). */
  private lastBusy = 0;

  constructor(
    readonly role: Role,
    private station: Station,
    private grid: WalkGrid
  ) {
    this.x = station.chair.x;
    this.y = station.chair.y;
  }

  /** Called with the real mode whenever it changes. */
  setMode(mode: AgentMode) {
    if (mode === this.lastQueued) return;
    this.lastQueued = mode;
    this.queue.push(mode);
    // Never fall far behind reality: keep at most two pending modes,
    // but always keep a completion or an error so the user sees it.
    while (this.queue.length > 2) {
      const dropIndex = this.queue.findIndex((m, i) => i < this.queue.length - 1 && m !== "completed" && m !== "error");
      this.queue.splice(dropIndex === -1 ? 0 : dropIndex, 1);
    }
  }

  /**
   * Lead only: where to stand while a specialist works (next to that
   * agent's desk), or null to work at the lead's own desk.
   */
  setVisit(spot: Spot | null, now: number) {
    const same = spot && this.visit && spot.x === this.visit.x && spot.y === this.visit.y;
    if (same || (!spot && !this.visit)) return;
    this.visit = spot;
    if (this.shown === "working" && !this.queue.length) this.begin("working", now);
  }

  get mode(): AgentMode {
    return this.shown;
  }

  private targetFor(mode: AgentMode): Spot | null {
    const st = this.station;
    switch (mode) {
      case "idle":
        return st.chair;
      case "working":
        return this.role === "lead" ? this.visit ?? st.chair : st.chair;
      case "thinking":
        return st.board ?? st.chair;
      case "completed":
      case "error":
        return st.stand;
    }
  }

  private begin(mode: AgentMode, now: number) {
    const target = this.targetFor(mode);
    this.target = target;
    this.shown = mode;
    this.lastBusy = now;
    const sitting = target === this.station.chair;
    const there = target && Math.abs(target.x - this.x) < 0.05 && Math.abs(target.y - this.y) < 0.05;
    if (target && !there) {
      this.seated = false;
      this.path = this.grid.path({ x: this.x, y: this.y }, target);
      this.arrivedAt = 0;
    } else {
      this.path = [];
      this.seated = sitting;
      this.arrive(target, now);
    }
  }

  private arrive(target: Spot | null, now: number) {
    this.arrivedAt = now;
    if (target) {
      this.x = target.x;
      this.y = target.y;
      this.view = target.view;
      this.mirror = false;
    }
    this.seated = target === this.station.chair;
  }

  update(dt: number, now: number) {
    // Start the next mode once the current one has been on screen long enough.
    const done = this.path.length === 0 && this.arrivedAt > 0 && now - this.arrivedAt >= MIN_DWELL[this.shown];
    if (this.queue.length && (done || this.shown === "idle")) {
      this.begin(this.queue.shift()!, now);
    }
    if (this.shown !== "idle") this.lastBusy = now;

    if (this.path.length) {
      let budget = SPEED * dt;
      while (budget > 0 && this.path.length) {
        const next = this.path[0];
        const dx = next.x - this.x;
        const dy = next.y - this.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 1e-6) {
          const f = facing(dx, dy);
          this.view = f.view;
          this.mirror = f.mirror;
        }
        if (dist <= budget) {
          this.x = next.x;
          this.y = next.y;
          this.path.shift();
          budget -= dist;
          this.walkDist += dist;
        } else {
          this.x += (dx / dist) * budget;
          this.y += (dy / dist) * budget;
          this.walkDist += budget;
          budget = 0;
        }
      }
      if (!this.path.length) this.arrive(this.target, now);
    }
  }

  frame(now: number): CharacterFrame {
    const walking = this.path.length > 0;
    const t = now / 1000;
    let arms: Arms = "down";
    let eyes: Eyes = "center";
    let step = -1;
    let bob = 0;
    let view = this.view;
    const mirror = this.mirror;
    let bubble: CharacterFrame["bubble"] = null;
    const seated = this.seated && !walking;

    if (walking) {
      step = Math.floor(this.walkDist * 4.2) % 4;
      arms = step === 0 ? "swingA" : step === 2 ? "swingB" : "down";
      bob = step % 2 === 1 ? -1 : 0;
    } else {
      const since = now - this.arrivedAt;
      switch (this.shown) {
        case "idle":
          if (seated) {
            view = "back";
            arms = "rest";
            bob = Math.sin(t * 1.6 + this.x) > 0.7 ? -1 : 0;
            if (this.lastBusy > 0 ? now - this.lastBusy > DOZE_AFTER : now > DOZE_AFTER) {
              bob = 1;
              bubble = "sleep";
            }
          } else {
            bob = Math.sin(t * 2.2) > 0.6 ? -1 : 0;
            eyes = t % 7 > 6.85 ? "closed" : "center";
          }
          break;
        case "working":
          if (seated) {
            view = "back";
            arms = Math.floor(t * 7 + this.x) % 2 === 0 ? "type1" : "type2";
            bob = Math.floor(t * 1.5) % 4 === 0 ? -1 : 0;
            bubble = "type";
          } else {
            // Lead standing at a specialist's desk, watching the screen.
            view = "back";
            arms = Math.floor(t * 0.7) % 3 === 0 ? "point" : "down";
          }
          break;
        case "thinking":
          if (since < 900) {
            view = "back"; // reading the task on the board
            arms = "point";
          } else {
            view = "front";
            arms = "chin";
            eyes = Math.floor(t * 0.8) % 2 === 0 ? "up" : "right";
          }
          bubble = "think";
          break;
        case "completed":
          view = "front";
          if (since < 1800) {
            arms = Math.floor(t * 6) % 2 === 0 ? "up1" : "up2";
            bob = Math.floor(t * 6) % 2 === 0 ? -2 : 0;
          }
          bubble = "done";
          break;
        case "error":
          view = "front";
          arms = "head";
          eyes = Math.floor(t * 2) % 3 === 0 ? "closed" : "center";
          bubble = "error";
          break;
      }
    }

    return {
      x: this.x,
      y: this.y,
      seated,
      mirror,
      pose: { view, arms, eyes: bubble === "sleep" ? "closed" : eyes, step, bob, seated },
      shown: this.shown,
      walking,
      bubble,
    };
  }
}
