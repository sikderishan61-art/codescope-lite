import { findCycles, forceLayout } from "./graph";

describe("findCycles", () => {
  it("finds strongly connected groups and ignores acyclic edges", () => {
    const edges = [
      { source: "a", target: "b" }, { source: "b", target: "c" }, { source: "c", target: "a" },
      { source: "c", target: "d" }, { source: "d", target: "e" }, { source: "e", target: "d" },
    ];
    expect(findCycles(["a", "b", "c", "d", "e", "f"], edges)).toEqual([["a", "b", "c"], ["d", "e"]]);
  });
  it("returns nothing for a DAG and ignores self-loops", () => {
    expect(findCycles(["a", "b"], [{ source: "a", target: "b" }, { source: "a", target: "a" }])).toEqual([]);
  });
});

describe("forceLayout", () => {
  const ids = ["a", "b", "c", "d"];
  const edges = [{ source: "a", target: "b" }, { source: "b", target: "c" }];
  it("is deterministic and keeps nodes inside the viewport", () => {
    const one = forceLayout(ids, edges, 900, 540);
    expect(forceLayout(ids, edges, 900, 540)).toEqual(one);
    for (const p of one) {
      expect(p.x).toBeGreaterThanOrEqual(0);
      expect(p.x).toBeLessThanOrEqual(900);
      expect(p.y).toBeGreaterThanOrEqual(0);
      expect(p.y).toBeLessThanOrEqual(540);
    }
  });
  it("handles empty input", () => expect(forceLayout([], [], 100, 100)).toEqual([]));
});
