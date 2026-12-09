import { describe, expect, it } from "vitest";

import { commandCenterReducer, createInitialState } from "../store/commandCenterStore";
import { detectAgent } from "../utils/detectAgent";

describe("commandCenterReducer", () => {
  it("tracks a command from send to completion", () => {
    let state = createInitialState();

    state = commandCenterReducer(state, { type: "command/sent", text: "research AI", guessedAgent: "research", agentName: "Research" });
    expect(state.systemState).toBe("WORKING");

    state = commandCenterReducer(state, { type: "command/accepted", taskId: "t1", agent: "research", agentName: "Research", intent: "RESEARCH" });
    expect(state.activeTaskId).toBe("t1");

    state = commandCenterReducer(state, { type: "task/finished", taskId: "t1", status: "COMPLETED" });
    expect(state.systemState).toBe("COMPLETED");
    expect(state.activeAgent).toBeNull();
    expect(state.messages.at(-1)?.text).toContain("completed");
  });

  it("does not claim an agent ran for GENERAL intents", () => {
    const state = commandCenterReducer(createInitialState(), {
      type: "command/accepted",
      taskId: "t2",
      agent: null,
      agentName: "AMY",
      intent: "GENERAL",
    });

    expect(state.activeAgent).toBeNull();
    expect(state.messages.at(-1)?.text).toContain("no specialist agent");
  });

  it("ignores finish events for other tasks", () => {
    const state = createInitialState();
    expect(commandCenterReducer(state, { type: "task/finished", taskId: "other", status: "FAILED" })).toBe(state);
  });
});

describe("detectAgent", () => {
  it("guesses from keywords and defaults to content", () => {
    expect(detectAgent("Analyze competitor posts")).toBe("competitor");
    expect(detectAgent("hashtags for AI")).toBe("keyword");
    expect(detectAgent("hello")).toBe("content");
  });
});
