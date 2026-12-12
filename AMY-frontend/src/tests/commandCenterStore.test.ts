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

describe("campaign messages", () => {
  it("explains the pipeline, reports each step and shows the poster", () => {
    let state = createInitialState();
    state = commandCenterReducer(state, { type: "command/sent", text: "campaign about AI", guessedAgent: "research", agentName: "Research" });
    state = commandCenterReducer(state, { type: "command/accepted", taskId: "c1", agent: null, agentName: "AMY", intent: "CAMPAIGN" });
    expect(state.messages.at(-1)?.text).toContain("Research → Content → Creative");
    expect(state.messages.at(-1)?.text).not.toContain("no specialist agent");
    expect(state.activeAgent).toBe("research");

    state = commandCenterReducer(state, { type: "task/step", taskId: "c1", agent: "content" });
    expect(state.activeAgent).toBe("content");
    expect(state.messages.at(-1)?.text).toContain("writing the post");
    const before = state.messages.length;
    state = commandCenterReducer(state, { type: "task/step", taskId: "c1", agent: "content" });
    expect(state.messages.length).toBe(before);
    expect(commandCenterReducer(state, { type: "task/step", taskId: "other", agent: "creative" })).toBe(state);

    state = commandCenterReducer(state, {
      type: "task/finished",
      taskId: "c1",
      status: "COMPLETED",
      poster: { assetId: "a1", postId: "p1" },
    });
    expect(state.messages.at(-1)?.poster).toEqual({ assetId: "a1", postId: "p1" });
    expect(state.messages.at(-1)?.text).toContain("campaign is ready");
    expect(state.activeIntent).toBeNull();
  });

  it("does not attach a poster to a failed run", () => {
    let state = commandCenterReducer(createInitialState(), {
      type: "command/accepted", taskId: "c2", agent: null, agentName: "AMY", intent: "CAMPAIGN",
    });
    state = commandCenterReducer(state, {
      type: "task/finished", taskId: "c2", status: "FAILED", detail: "boom", poster: { assetId: "a", postId: "p" },
    });
    expect(state.messages.at(-1)?.poster).toBeUndefined();
    expect(state.systemState).toBe("ERROR");
  });
});
