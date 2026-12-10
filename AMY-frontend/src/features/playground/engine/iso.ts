/** Isometric projection helpers. World units are floor tiles; z is height in tiles. */

export const HW = 32; // half tile width (px at zoom 1)
export const HH = 16; // half tile height
export const ZH = 32; // px per unit of height

export interface Pt {
  x: number;
  y: number;
}

export function project(x: number, y: number, z = 0): Pt {
  return { x: (x - y) * HW, y: (x + y) * HH - z * ZH };
}

export interface Box {
  x: number;
  y: number;
  z: number;
  w: number; // along x
  d: number; // along y
  h: number; // height
}

export interface Faces {
  top: string;
  left: string; // face toward +y (lower-left on screen)
  right: string; // face toward +x (lower-right on screen)
}

type Ctx = CanvasRenderingContext2D;

export function poly(ctx: Ctx, pts: Pt[]) {
  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  for (let i = 1; i < pts.length; i += 1) ctx.lineTo(pts[i].x, pts[i].y);
  ctx.closePath();
}

export function topFace(b: Box): Pt[] {
  const z = b.z + b.h;
  return [project(b.x, b.y, z), project(b.x + b.w, b.y, z), project(b.x + b.w, b.y + b.d, z), project(b.x, b.y + b.d, z)];
}

export function leftFace(b: Box): Pt[] {
  const y = b.y + b.d;
  return [project(b.x, y, b.z + b.h), project(b.x + b.w, y, b.z + b.h), project(b.x + b.w, y, b.z), project(b.x, y, b.z)];
}

export function rightFace(b: Box): Pt[] {
  const x = b.x + b.w;
  return [project(x, b.y, b.z + b.h), project(x, b.y + b.d, b.z + b.h), project(x, b.y + b.d, b.z), project(x, b.y, b.z)];
}

export function drawBox(ctx: Ctx, b: Box, f: Faces, edge?: string) {
  ctx.fillStyle = f.left;
  poly(ctx, leftFace(b));
  ctx.fill();
  ctx.fillStyle = f.right;
  poly(ctx, rightFace(b));
  ctx.fill();
  ctx.fillStyle = f.top;
  poly(ctx, topFace(b));
  ctx.fill();
  if (edge) {
    ctx.strokeStyle = edge;
    ctx.lineWidth = 1;
    poly(ctx, topFace(b));
    ctx.stroke();
  }
}

/** Screen-space bounding rectangle of a box (for hit-testing). */
export function boxBounds(b: Box) {
  const pts = [...topFace(b), ...leftFace(b), ...rightFace(b)];
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  return { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) };
}

/**
 * Sets a transform so that drawing in local pixels lands on a vertical plane
 * running along +x at depth `y`, top-left at (x, y, z). 16 local px = 1 tile.
 */
export function planeX(ctx: Ctx, x: number, y: number, z: number) {
  const o = project(x, y, z);
  ctx.transform(HW / 16, HH / 16, 0, ZH / 16, o.x, o.y);
}

/** Same, for drawing flat on the floor (u along +x, v along +y). */
export function planeFloor(ctx: Ctx, x: number, y: number, z = 0) {
  const o = project(x, y, z);
  ctx.transform(HW / 16, HH / 16, -HW / 16, HH / 16, o.x, o.y);
}
