import { describe, expect, it } from "vitest";

import { firstName } from "../app/layouts/AppHeader";
import { pickDraft } from "../features/command-center/components/DraftCard";
import { weekDays } from "../features/command-center/components/WeekCard";
import type { Post } from "../types/content";

const post = (id: string, status: Post["status"], created_at: number): Post => ({
  id,
  status,
  created_at,
  title: id,
  hook: "",
  body: "",
  cta: "",
  hashtags: [],
});

describe("pickDraft", () => {
  it("prefers the newest post in review, then drafts, then approved", () => {
    const posts = [post("d1", "DRAFT", 30), post("r1", "REVIEW", 10), post("r2", "REVIEW", 20)];
    expect(pickDraft(posts)?.id).toBe("r2");
    expect(pickDraft([post("a", "APPROVED", 50), post("d", "DRAFT", 1)])?.id).toBe("d");
  });

  it("falls back to the newest post of any status, or null", () => {
    expect(pickDraft([post("p1", "PUBLISHED", 1), post("p2", "SCHEDULED", 2)])?.id).toBe("p2");
    expect(pickDraft([])).toBeNull();
  });
});

describe("weekDays", () => {
  it("returns Monday to Sunday of the given week", () => {
    const days = weekDays(new Date(2026, 11, 10)); // Thursday
    expect(days).toHaveLength(7);
    expect(days[0].getDay()).toBe(1);
    expect(days[0].getDate()).toBe(7);
    expect(days[6].getDate()).toBe(13);
  });
});

describe("firstName", () => {
  it("uses the first word of the name, else the e-mail", () => {
    expect(firstName("Priya Shah", "p@x.test")).toBe("Priya");
    expect(firstName("", "ana@acme.test")).toBe("ana");
  });
});
