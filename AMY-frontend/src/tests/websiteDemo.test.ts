import { describe, expect, it } from "vitest";

import { WORKER_IDS } from "../features/playground/team";
import { DEMO_LENGTH_MS, DEMO_STEPS, demoScene, stepAt } from "../website/demo";

describe("website demo replay", () => {
  it("walks through the steps in order and loops", () => {
    expect(stepAt(0).index).toBe(0);
    expect(stepAt(DEMO_STEPS[0].ms).index).toBe(1);
    expect(stepAt(DEMO_LENGTH_MS - 1).index).toBe(DEMO_STEPS.length - 1);
    expect(stepAt(DEMO_LENGTH_MS).index).toBe(0);
  });

  it("only uses real agents and shows each step's workers", () => {
    for (const step of DEMO_STEPS) {
      for (const id of [...step.working, ...step.done, ...(step.visit ? [step.visit] : [])]) {
        expect(WORKER_IDS).toContain(id);
      }
    }
    const research = DEMO_STEPS.findIndex((s) => s.working.includes("research"));
    const scene = demoScene(research, 0, 0);
    expect(scene.team.research.mode).toBe("working");
    expect(scene.visit).toBe("research");
  });

  it("flashes the publish screen once per loop", () => {
    const publish = DEMO_STEPS.findIndex((s) => s.published);
    expect(demoScene(0, 0, 0).postSignal).toBeNull();
    const first = demoScene(publish, 0, 1).postSignal;
    expect(first).not.toBeNull();
    // next loop starts without a new flash, then flashes again on its publish step
    expect(demoScene(0, 1, 1).postSignal?.at).toBe(first?.at);
    expect(demoScene(publish, 1, 2).postSignal?.at).not.toBe(first?.at);
  });
});
