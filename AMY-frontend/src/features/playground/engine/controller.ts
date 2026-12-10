/**
 * Moves the one AMY character in response to her real mode.
 *
 * Modes come from the live agent model (real events). The controller only
 * decides *how* to show each one: where to stand, how to walk there, and
 * a minimum time on screen so a fast task is still visible. It never
 * invents a mode on its own.
 */

import type { AgentMode } from "../agentModel";
import type { Arms, Eyes, Pose, View } from "./sprites";

export interface Spot {
  x: number;
  y: number;
  view: View;
  mirror: boolean;
}

/** Character spots on the main platform (tile coordinates). */
export const SPOTS = {
  idle: { x: 3.3, y: 6.0, view: "front", mirror: true },
  board: { x: 6.6, y: 1.5, view: "back", mirror: false },
  chair: { x: 9.7, y: 5.15, view: "back", mirror: false },
  celebrate: { x: 8.2, y: 6.1, view: "front", mirror: false },
} satisfies Record<string, Spot>;

/** Obstacles the walking path must avoid (axis-aligned, in tiles). */
export const OBSTACLES = [{ x0: 8.6, y0: 3.2, x1: 10.8, y1: 4.5 }];

/** Minimum time (ms) a mode stays on screen before the next one plays. */
export const MIN_DWELL: Record<AgentMode, number> = {
  idle: 0,
  thinking: 1400,
  working: 2200,
  completed: 2600,
  error: 0,
};

const SPEED = 2.6; // tiles per second

interface Pt {
  x: number;
  y: number;
}

function segmentHits(a: Pt, b: Pt): boolean {
  return OBSTACLES.some((o) => {
    if (a.x === b.x) {
      const [y0, y1] = a.y < b.y ? [a.y, b.y] : [b.y, a.y];
      return a.x > o.x0 && a.x < o.x1 && y1 > o.y0 && y0 < o.y1;
    }
    const [x0, x1] = a.x < b.x ? [a.x, b.x] : [b.x, a.x];
    return a.y > o.y0 && a.y < o.y1 && x1 > o.x0 && x0 < o.x1;
  });
}

/** Grid-style L path (x then y, or y then x) that avoids obstacles. */
export function planPath(from: Pt, to: Pt): Pt[] {
  const viaX = { x: to.x, y: from.y };
  const viaY = { x: from.x, y: to.y };
  if (!segmentHits(from, viaX) && !segmentHits(viaX, to)) return [viaX, to];
  if (!segmentHits(from, viaY) && !segmentHits(viaY, to)) return [viaY, to];
  // Go around: down past the obstacles first.
  const detourY = Math.max(...OBSTACLES.map((o) => o.y1)) + 0.6;
  return [{ x: from.x, y: detourY }, { x: to.x, y: detourY }, to];
}

/** Facing for a step along +x / +y / −x / −y. */
export function facing(dx: number, dy: number): { view: View; mirror: boolean } {
  if (Math.abs(dx) >= Math.abs(dy)) return dx >= 0 ? { view: "front", mirror: false } : { view: "back", mirror: true };
  return dy >= 0 ? { view: "front", mirror: true } : { view: "back", mirror: false };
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
  bubble: "think" | "done" | "error" | null;
}

export class CharacterController {
  x = SPOTS.idle.x;
  y = SPOTS.idle.y;
  private view: View = "front";
  private mirror = true;
  private shown: AgentMode = "idle";
  private queue: AgentMode[] = [];
  private lastQueued: AgentMode = "idle";
  private path: Pt[] = [];
  private seated = false;
  private arrivedAt = 0;
  private target: Spot | null = null;
  private walkDist = 0;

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

  get mode(): AgentMode {
    return this.shown;
  }

  get pending(): readonly AgentMode[] {
    return this.queue;
  }

  private targetFor(mode: AgentMode, previous: AgentMode): Spot | null {
    switch (mode) {
      case "idle":
        return SPOTS.idle;
      case "working":
        return SPOTS.chair;
      case "thinking":
        // Between two steps of the same task AMY stays at the desk.
        return previous === "working" ? null : SPOTS.board;
      case "completed":
        return this.seated || previous === "working" || previous === "thinking" ? SPOTS.celebrate : null;
      case "error":
        return null; // stop where she is
    }
  }

  private begin(mode: AgentMode, now: number) {
    const previous = this.shown;
    const keepSeated = mode === "thinking" && previous === "working";
    const target = this.targetFor(mode, previous);
    this.target = target;
    this.shown = mode;
    if (!keepSeated) this.seated = false;
    if (target && (Math.abs(target.x - this.x) > 0.05 || Math.abs(target.y - this.y) > 0.05)) {
      this.path = planPath({ x: this.x, y: this.y }, target);
      this.arrivedAt = 0;
    } else {
      this.path = [];
      this.arrive(target, now);
    }
  }

  private arrive(target: Spot | null, now: number) {
    this.arrivedAt = now;
    if (target) {
      this.x = target.x;
      this.y = target.y;
      this.view = target.view;
      this.mirror = target.mirror;
    }
    if (this.shown === "working") this.seated = true;
    if (this.shown === "completed" || this.shown === "error") {
      this.view = "front";
    }
  }

  update(dt: number, now: number) {
    // Start the next mode once the current one has been on screen long enough.
    const done = this.path.length === 0 && this.arrivedAt > 0 && now - this.arrivedAt >= MIN_DWELL[this.shown];
    if (this.queue.length && (done || this.shown === "idle")) {
      this.begin(this.queue.shift()!, now);
    }

    if (this.path.length) {
      let budget = SPEED * dt;
      while (budget > 0 && this.path.length) {
        const next = this.path[0];
        const dx = next.x - this.x;
        const dy = next.y - this.y;
        const dist = Math.hypot(dx, dy);
        const f = facing(dx, dy);
        this.view = f.view;
        this.mirror = f.mirror;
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
    let mirror = this.mirror;
    let bubble: CharacterFrame["bubble"] = null;

    if (walking) {
      step = Math.floor(this.walkDist * 4.2) % 4;
      arms = step === 0 ? "swingA" : step === 2 ? "swingB" : "down";
      bob = step % 2 === 1 ? -1 : 0;
      eyes = mirror ? "left" : "right";
    } else {
      const since = now - this.arrivedAt;
      switch (this.shown) {
        case "idle": {
          // Breathing, blinking and an occasional look around.
          bob = Math.sin(t * 2.2) > 0.6 ? -1 : 0;
          const cycle = t % 7;
          eyes = cycle > 6.85 ? "closed" : cycle > 4 && cycle < 5 ? "left" : cycle > 5 && cycle < 6 ? "right" : "center";
          if (cycle > 2.2 && cycle < 3.4) mirror = !mirror;
          break;
        }
        case "working":
          view = "back";
          arms = Math.floor(t * 7) % 2 === 0 ? "type1" : "type2";
          bob = Math.floor(t * 1.5) % 4 === 0 ? -1 : 0;
          break;
        case "thinking":
          if (this.seated) {
            view = "back";
            arms = "type1";
            bubble = "think";
          } else if (since < 900) {
            view = "back"; // reading the task on the board
            arms = "point";
          } else {
            view = "front";
            mirror = false;
            arms = "chin";
            eyes = Math.floor(t * 0.8) % 2 === 0 ? "up" : "right";
            bubble = "think";
          }
          break;
        case "completed":
          view = "front";
          if (since < 2200) {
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
      seated: this.seated && !walking,
      mirror,
      pose: { view, arms, eyes, step, bob, seated: this.seated && !walking },
      shown: this.shown,
      walking,
      bubble,
    };
  }
}
