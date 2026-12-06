import { describe, expect, it } from "vitest";

import { NODE_LIMIT, shouldWarnNodeCount, toFlowEdges, toFlowNodes } from "@/lib/graph";
import type { GraphEdge, GraphNode } from "@/lib/types";

describe("graph helpers", () => {
  it("节点超过 300 时给出提示", () => {
    expect(shouldWarnNodeCount(NODE_LIMIT)).toBe(false);
    expect(shouldWarnNodeCount(NODE_LIMIT + 1)).toBe(true);
  });

  it("把服务端节点转换为 React Flow 节点", () => {
    const nodes: GraphNode[] = [
      { id: "n1", kind: "event", label: "开篇", x: 10, y: 20, data: { importance: 3 } },
    ];
    const flow = toFlowNodes(nodes);
    expect(flow[0].id).toBe("n1");
    expect(flow[0].position).toEqual({ x: 10, y: 20 });
    expect(flow[0].data.label).toBe("开篇");
  });

  it("把有向边转换为带箭头的边", () => {
    const edges: GraphEdge[] = [
      {
        id: "e1",
        source: "n1",
        target: "n2",
        type: "knows",
        label: "认识",
        directed: true,
        strength: 4,
        data: {},
      },
    ];
    const flow = toFlowEdges(edges);
    expect(flow[0].source).toBe("n1");
    expect(flow[0].markerEnd).toBeTruthy();
    expect(flow[0].label).toBe("认识");
  });
});
