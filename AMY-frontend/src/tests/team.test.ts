import { describe, expect, it } from "vitest";

import { WalkGrid } from "../features/playground/engine/controller";
import { clearWorkerErrors, createTeam, settleWorker, teamOnEvent, WORKERS } from "../features/playground/team";

const ev = (e: Record<string, unknown>) => e as { type: string } & Record<string, unknown>;

describe("team model", () => {
  it("has one worker per real backend agent module plus the scheduler", () => {
    expect(WORKERS.map((w) => w.id)).toEqual(["research", "competitor", "keyword", "content", "creative", "linkedin", "scheduler"]);
  });

  it("starts everyone idle with no invented activity", () => {
    const team = createTeam();
    expect(Object.values(team).every((w) => w.mode === "idle" && w.taskId === null && w.finished === 0)).toBe(true);
  });

  it("moves only the agent named in the event", () => {
    let team = teamOnEvent(createTeam(), ev({ type: "agent.started", task_id: "t", agent: "content" }), 10);
    expect(team.content.mode).toBe("working");
    expect(team.research.mode).toBe("idle");
    team = teamOnEvent(team, ev({ type: "agent.progress", task_id: "t", agent: "content", progress: 90, message: "Almost" }), 11);
    expect(team.content.progress).toBe(90);
    team = teamOnEvent(team, ev({ type: "agent.completed", task_id: "t", agent: "content", progress: 100 }), 12);
    expect(team.content).toMatchObject({ mode: "completed", finished: 1 });
    // settle only if nothing newer happened
    expect(settleWorker(team, "content", 11).content.mode).toBe("completed");
    expect(settleWorker(team, "content", 12).content.mode).toBe("idle");
  });

  it("ignores unknown agent names", () => {
    const team = createTeam();
    expect(teamOnEvent(team, ev({ type: "agent.started", task_id: "t", agent: "robot" }), 1)).toBe(team);
  });

  it("marks the worker running a failed task, and only that one", () => {
    let team = teamOnEvent(createTeam(), ev({ type: "agent.started", task_id: "a", agent: "keyword" }), 1);
    team = teamOnEvent(team, ev({ type: "agent.started", task_id: "b", agent: "creative" }), 1);
    team = teamOnEvent(team, ev({ type: "task.failed", task_id: "a", error: "boom" }), 2);
    expect(team.keyword).toMatchObject({ mode: "error", error: "boom" });
    expect(team.creative.mode).toBe("working");
    expect(clearWorkerErrors(team).keyword.mode).toBe("idle");
  });

  it("maps post events to the scheduler and LinkedIn agents", () => {
    let team = teamOnEvent(createTeam(), ev({ type: "post.scheduled", post_id: "p" }), 1);
    expect(team.scheduler.mode).toBe("completed");
    team = teamOnEvent(team, ev({ type: "post.published", post_id: "p" }), 2);
    expect(team.linkedin.mode).toBe("completed");
    team = teamOnEvent(team, ev({ type: "post.publish_failed", post_id: "p", error: "token expired" }), 3);
    expect(team.scheduler).toMatchObject({ mode: "error", error: "token expired" });
  });
});

describe("walk grid", () => {
  it("routes around a desk", () => {
    const grid = new WalkGrid(10, 10, [{ x0: 3, y0: 3, x1: 7, y1: 5 }], 0);
    const path = grid.path({ x: 5, y: 2 }, { x: 5, y: 6.5 });
    expect(path.at(-1)).toEqual({ x: 5, y: 6.5 });
    // every corner stays out of the desk
    for (const p of path.slice(0, -1)) expect(grid.isBlocked(p)).toBe(false);
    expect(path.length).toBeGreaterThan(1);
  });
});
