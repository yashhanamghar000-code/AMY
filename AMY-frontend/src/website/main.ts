/**
 * aamy.online: the public website. Static HTML (website/index.html) plus this
 * script, which paints the agent avatars and runs the pixel office hero with
 * the same engine as the app's Playground, fed by a labelled demo replay.
 */

import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "./site.css";

import { PlaygroundEngine, type Target } from "../features/playground/engine/scene";
import { AMY_LOOK, spriteFor, type Look } from "../features/playground/engine/sprites";
import { WORKER_BY_ID, WORKERS, isWorkerId } from "../features/playground/team";
import { DEMO_STEPS, DEMO_LENGTH_MS, demoScene, stepAt } from "./demo";

/** Where Sign in / Get started point. Build-time setting; default is the live app. */
export const APP_URL = (import.meta.env.VITE_APP_URL || "https://app.aamy.online").replace(/\/+$/, "");

function linkToApp() {
  document.querySelectorAll<HTMLAnchorElement>("a[data-app]").forEach((a) => {
    a.href = APP_URL + (a.dataset.app ?? "/");
  });
}

function paintAvatars() {
  document.querySelectorAll<HTMLCanvasElement>("canvas[data-look]").forEach((canvas) => {
    const key = canvas.dataset.look ?? "";
    const look: Look = key === "amy" ? AMY_LOOK : isWorkerId(key) ? WORKER_BY_ID[key].look : AMY_LOOK;
    const sprite = spriteFor({ view: "front", arms: "down", eyes: "center", step: -1, bob: 0, seated: false }, look);
    const ctx = canvas.getContext("2d");
    if (!sprite || !ctx) return;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(sprite, 2, 1, 16, 16, 0, 0, canvas.width, canvas.height);
  });
}

function showAgent(target: Target) {
  const id = target.startsWith("worker:") ? target.slice(7) : "amy";
  const card = document.getElementById(`agent-${id}`);
  if (!card) return;
  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.classList.remove("flash");
  void card.offsetWidth; // restart the highlight animation
  card.classList.add("flash");
}

function tag(name: string, lead = false): { el: HTMLDivElement; bubble: HTMLSpanElement } {
  const el = document.createElement("div");
  el.className = lead ? "otag otag-lead" : "otag";
  const label = document.createElement("span");
  label.className = "otag-name";
  label.textContent = name;
  const bubble = document.createElement("span");
  bubble.className = "otag-bubble";
  el.append(bubble, label);
  return { el, bubble };
}

function startOffice() {
  const canvas = document.getElementById("office") as HTMLCanvasElement | null;
  const labels = document.getElementById("office-labels");
  const caption = document.getElementById("office-caption");
  const steps = document.getElementById("office-steps");
  if (!canvas || !labels || !caption || !steps) return;

  const engine = new PlaygroundEngine(canvas, { onSelect: showAgent, moveCamera: false });

  const amy = tag("AMY", true);
  labels.append(amy.el);
  engine.setLabel("agent", amy.el);
  const workers = new Map(
    WORKERS.map((w) => {
      const t = tag(w.name.replace(" Agent", ""));
      labels.append(t.el);
      engine.setLabel(`worker:${w.id}`, t.el);
      return [w.id, t] as const;
    })
  );

  steps.replaceChildren(...DEMO_STEPS.map(() => document.createElement("i")));

  const started = performance.now();
  let shown = -1;
  let published = 0;
  const tick = () => {
    const elapsed = performance.now() - started;
    const { index, step } = stepAt(elapsed);
    const round = Math.floor(elapsed / DEMO_LENGTH_MS);
    const key = round * DEMO_STEPS.length + index;
    if (key === shown) return;
    shown = key;
    if (step.published) published += 1;
    engine.setState(demoScene(index, round, published));
    caption.textContent = step.caption;
    amy.el.classList.toggle("on", step.amy !== "idle"); // her words are the caption bar
    for (const [id, t] of workers) {
      const on = step.working.includes(id);
      t.el.classList.toggle("on", on);
      t.bubble.textContent = on ? WORKER_BY_ID[id].doing : "";
    }
    steps.querySelectorAll("i").forEach((dot, i) => dot.classList.toggle("on", i <= index));
  };
  tick();
  window.setInterval(tick, 200);
}

linkToApp();
paintAvatars();
startOffice();
const year = document.getElementById("year");
if (year) year.textContent = String(new Date().getFullYear());
