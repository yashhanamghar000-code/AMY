/**
 * Pixel-art sprite for AMY, the one agent. Frames are drawn from small
 * pixel maps at 1:1 (20×32 px), outlined, cached, and scaled up with
 * nearest-neighbour sampling by the scene.
 */

export type View = "front" | "back";
export type Arms =
  | "down"
  | "swingA"
  | "swingB"
  | "type1"
  | "type2"
  | "chin"
  | "point"
  | "up1"
  | "up2"
  | "head";
export type Eyes = "center" | "left" | "right" | "up" | "closed";

export interface Pose {
  view: View;
  arms: Arms;
  eyes: Eyes;
  /** Walk cycle 0–3; -1 = standing. */
  step: number;
  /** Vertical body offset in pixels (breathing / bounce). */
  bob: number;
  seated: boolean;
}

export const SPRITE_W = 20;
export const SPRITE_H = 32;
/** Feet sit on this sprite row (the anchor point). */
export const FEET_Y = 29;

const C = {
  outline: "#070b16",
  hair: "#3b2417",
  hairHi: "#5a3a26",
  skin: "#f1c27d",
  skinShade: "#d39a5e",
  eye: "#111827",
  shirt: "#2f6fe4",
  shirtShade: "#2153b8",
  shirtHi: "#4f8bff",
  collar: "#e2e8f0",
  badge: "#facc15",
  pants: "#334155",
  pantsShade: "#1e293b",
  shoe: "#f1f5f9",
  shoeShade: "#94a3b8",
};

type Ctx = CanvasRenderingContext2D;
const OX = 2; // left margin for the outline / raised arms
const OY = 2;

function px(ctx: Ctx, x: number, y: number, w: number, h: number, color: string) {
  ctx.fillStyle = color;
  ctx.fillRect(OX + x, OY + y, w, h);
}

function head(ctx: Ctx, pose: Pose, b: number) {
  if (pose.view === "back") {
    px(ctx, 4, 1 + b, 8, 8, C.hair);
    px(ctx, 5, 1 + b, 5, 1, C.hairHi);
    px(ctx, 4, 7 + b, 1, 1, C.skinShade); // ears
    px(ctx, 11, 7 + b, 1, 1, C.skinShade);
    px(ctx, 7, 9 + b, 2, 1, C.skinShade); // neck
    return;
  }
  px(ctx, 5, 3 + b, 6, 6, C.skin);
  px(ctx, 5, 8 + b, 6, 1, C.skinShade);
  px(ctx, 4, 1 + b, 8, 2, C.hair);
  px(ctx, 5, 1 + b, 4, 1, C.hairHi);
  px(ctx, 4, 3 + b, 1, 4, C.hair);
  px(ctx, 11, 3 + b, 1, 3, C.hair);
  px(ctx, 5, 3 + b, 4, 1, C.hair); // fringe
  px(ctx, 11, 6 + b, 1, 1, C.skinShade); // ear
  const eyeY = (pose.eyes === "up" ? 5 : 6) + b;
  const shift = pose.eyes === "left" ? -1 : pose.eyes === "right" ? 1 : 0;
  const eyeColor = pose.eyes === "closed" ? C.skinShade : C.eye;
  px(ctx, 6 + shift, eyeY, 1, 1, eyeColor);
  px(ctx, 9 + shift, eyeY, 1, 1, eyeColor);
  px(ctx, 7, 8 + b, 2, 1, "#c0794b"); // mouth
  px(ctx, 7, 9 + b, 2, 1, C.skinShade); // neck
}

function torso(ctx: Ctx, pose: Pose, b: number) {
  px(ctx, 4, 10 + b, 8, 8, C.shirt);
  px(ctx, 4, 10 + b, 1, 8, C.shirtShade);
  px(ctx, 11, 10 + b, 1, 8, C.shirtShade);
  px(ctx, 4, 17 + b, 8, 1, C.shirtShade);
  if (pose.view === "front") {
    px(ctx, 6, 10 + b, 4, 1, C.collar);
    px(ctx, 7, 11 + b, 2, 1, C.collar);
    px(ctx, 5, 12 + b, 1, 4, C.shirtHi); // zip / lapel light
    px(ctx, 9, 13 + b, 1, 2, C.badge); // ID badge
  } else {
    px(ctx, 5, 10 + b, 6, 2, C.shirtShade); // hood
    px(ctx, 6, 11 + b, 4, 1, C.shirt);
  }
}

function legs(ctx: Ctx, pose: Pose, b: number) {
  if (pose.seated) return; // hidden by the chair
  const leftDown = pose.step === 0 ? 1 : pose.step === 2 ? -1 : 0;
  const rightDown = -leftDown;
  const leg = (x: number, d: number) => {
    px(ctx, x, 18 + b, 3, 7 + d, C.pants);
    px(ctx, x + (x < 8 ? 0 : 2), 18 + b, 1, 7 + d, C.pantsShade);
    px(ctx, x - (x < 8 ? 1 : 0), 25 + b + d, 4, 2, C.shoe);
    px(ctx, x - (x < 8 ? 1 : 0), 26 + b + d, 4, 1, C.shoeShade);
  };
  leg(5, leftDown);
  leg(8, rightDown);
}

function arms(ctx: Ctx, pose: Pose, b: number) {
  const sleeve = (x: number, y: number, h: number) => px(ctx, x, y + b, 1, h, C.shirtShade);
  const hand = (x: number, y: number, w = 1, h = 2) => px(ctx, x, y + b, w, h, pose.view === "back" && y > 14 ? C.skinShade : C.skin);
  switch (pose.arms) {
    case "down":
      sleeve(3, 10, 6); hand(3, 16);
      sleeve(12, 10, 6); hand(12, 16);
      break;
    case "swingA":
      sleeve(3, 10, 5); hand(3, 15);
      sleeve(12, 11, 6); hand(12, 17);
      break;
    case "swingB":
      sleeve(3, 11, 6); hand(3, 17);
      sleeve(12, 10, 5); hand(12, 15);
      break;
    case "type1": // back view, elbows out, hands on the keyboard
      sleeve(3, 11, 4); px(ctx, 2, 14 + b, 1, 1, C.shirtShade);
      sleeve(12, 12, 3); px(ctx, 13, 14 + b, 1, 1, C.shirtShade);
      break;
    case "type2":
      sleeve(3, 12, 3); px(ctx, 2, 14 + b, 1, 1, C.shirtShade);
      sleeve(12, 11, 4); px(ctx, 13, 14 + b, 1, 1, C.shirtShade);
      break;
    case "chin":
      sleeve(3, 10, 6); hand(3, 16);
      sleeve(12, 10, 3); px(ctx, 11, 12 + b, 1, 1, C.shirtShade);
      hand(10, 8, 2, 2);
      break;
    case "point":
      sleeve(3, 10, 6); hand(3, 16);
      sleeve(12, 5, 6); hand(12, 3);
      break;
    case "up1":
      sleeve(3, 5, 6); hand(3, 3);
      sleeve(12, 5, 6); hand(12, 3);
      break;
    case "up2":
      sleeve(2, 5, 5); hand(2, 3);
      sleeve(13, 5, 5); hand(13, 3);
      break;
    case "head":
      sleeve(3, 5, 6); hand(4, 2, 1, 2);
      sleeve(12, 5, 6); hand(11, 2, 1, 2);
      break;
  }
}

/** Adds a 1-px dark outline around every opaque pixel. */
function outline(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const { width: w, height: h } = canvas;
  const img = ctx.getImageData(0, 0, w, h);
  const solid = (x: number, y: number) => x >= 0 && y >= 0 && x < w && y < h && img.data[(y * w + x) * 4 + 3] > 0;
  ctx.fillStyle = C.outline;
  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      if (!solid(x, y) && (solid(x - 1, y) || solid(x + 1, y) || solid(x, y - 1) || solid(x, y + 1))) {
        ctx.fillRect(x, y, 1, 1);
      }
    }
  }
}

const cache = new Map<string, HTMLCanvasElement | null>();

export function poseKey(pose: Pose): string {
  return `${pose.view}|${pose.arms}|${pose.eyes}|${pose.step}|${pose.bob}|${pose.seated ? 1 : 0}`;
}

/** The cached 20×32 frame for a pose (null where canvas is unavailable, e.g. tests). */
export function spriteFor(pose: Pose): HTMLCanvasElement | null {
  const key = poseKey(pose);
  if (cache.has(key)) return cache.get(key) ?? null;
  const canvas = document.createElement("canvas");
  canvas.width = SPRITE_W;
  canvas.height = SPRITE_H;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    cache.set(key, null);
    return null;
  }
  const b = pose.bob;
  // Back view: arms behind the torso would be hidden, so draw them first.
  if (pose.view === "back") arms(ctx, pose, b);
  legs(ctx, pose, b);
  torso(ctx, pose, b);
  head(ctx, pose, b);
  if (pose.view === "front") arms(ctx, pose, b);
  outline(canvas);
  cache.set(key, canvas);
  return canvas;
}
