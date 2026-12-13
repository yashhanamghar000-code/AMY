/**
 * Website hero: a scripted replay of one sample campaign in the pixel office.
 *
 * This is marketing illustration only and is labelled as a demo on the page.
 * The real app never uses it: there every move comes from real task events.
 */

import type { AgentMode } from "../features/playground/agentModel";
import type { SceneState } from "../features/playground/engine/scene";
import { WORKER_IDS, type WorkerId } from "../features/playground/team";

export interface DemoStep {
  /** How long the step stays on screen (ms). */
  ms: number;
  /** One-line caption under the office. */
  caption: string;
  amy: AgentMode;
  visit: WorkerId | null;
  working: WorkerId[];
  done: WorkerId[];
  board: SceneState["board"];
  /** The inbox printer prints (a new command arrived). */
  received?: boolean;
  /** The publish screen flashes (a post went live). */
  published?: boolean;
}

const quiet = { pending: 0, active: 0, done: 0, failed: 0 };

export const DEMO_COMMAND = "Write a LinkedIn post about our product launch";

export const DEMO_STEPS: readonly DemoStep[] = [
  { ms: 2600, caption: "Waiting for your command", amy: "idle", visit: null, working: [], done: [], board: quiet },
  {
    ms: 2400, caption: `You: “${DEMO_COMMAND}”`, amy: "thinking", visit: null, working: [], done: [],
    board: { ...quiet, pending: 1 }, received: true,
  },
  {
    ms: 4200, caption: "Research Agent reads the web and your sources", amy: "working", visit: "research",
    working: ["research"], done: [], board: { ...quiet, active: 1 },
  },
  {
    ms: 3400, caption: "Competitor Agent checks what others post", amy: "working", visit: "competitor",
    working: ["competitor"], done: ["research"], board: { ...quiet, active: 1 },
  },
  {
    ms: 3000, caption: "Keyword Agent picks hashtags", amy: "working", visit: "keyword",
    working: ["keyword"], done: ["competitor"], board: { ...quiet, active: 1 },
  },
  {
    ms: 4200, caption: "Content Agent writes the post in your brand voice", amy: "working", visit: "content",
    working: ["content"], done: ["keyword"], board: { ...quiet, active: 1 },
  },
  {
    ms: 4200, caption: "Image Agent designs the poster", amy: "working", visit: "creative",
    working: ["creative"], done: ["content"], board: { ...quiet, active: 1 },
  },
  {
    ms: 3200, caption: "Ready for your approval", amy: "completed", visit: null, working: [], done: ["creative"],
    board: { ...quiet, done: 1 },
  },
  {
    ms: 3400, caption: "Approved: LinkedIn Agent publishes it", amy: "working", visit: "linkedin",
    working: ["linkedin"], done: [], board: { ...quiet, active: 1 },
  },
  {
    ms: 3800, caption: "Published on LinkedIn", amy: "completed", visit: null, working: [], done: ["linkedin"],
    board: { ...quiet, done: 2 }, published: true,
  },
];

export const DEMO_LENGTH_MS = DEMO_STEPS.reduce((sum, s) => sum + s.ms, 0);

/** Which step is on screen `elapsed` ms after the loop started. */
export function stepAt(elapsed: number): { index: number; step: DemoStep } {
  let t = ((elapsed % DEMO_LENGTH_MS) + DEMO_LENGTH_MS) % DEMO_LENGTH_MS;
  for (let i = 0; i < DEMO_STEPS.length; i += 1) {
    if (t < DEMO_STEPS[i].ms) return { index: i, step: DEMO_STEPS[i] };
    t -= DEMO_STEPS[i].ms;
  }
  return { index: 0, step: DEMO_STEPS[0] };
}

/** Scene for one step. `round` counts finished loops (printer / screen signals must change). */
export function demoScene(index: number, round: number, publishedSoFar: number): SceneState {
  const step = DEMO_STEPS[index];
  const team = Object.fromEntries(
    WORKER_IDS.map((id) => {
      const mode: AgentMode = step.working.includes(id) ? "working" : step.done.includes(id) ? "completed" : "idle";
      return [id, { mode, progress: null }];
    })
  ) as SceneState["team"];
  const receivedAt = DEMO_STEPS.findIndex((s) => s.received);
  const publishAt = DEMO_STEPS.findIndex((s) => s.published);
  return {
    mode: step.amy,
    connected: true,
    workspaceName: "Your company",
    activity: step.caption,
    progress: null,
    visit: step.visit,
    team,
    board: step.board,
    receivedSignal: round + (index >= receivedAt ? 1 : 0),
    // The screen flashes when `at` changes: once per loop, on the publish step.
    postSignal: index >= publishAt ? { at: round + 1, ok: true } : round > 0 ? { at: round, ok: true } : null,
    published: publishedSoFar,
  };
}
