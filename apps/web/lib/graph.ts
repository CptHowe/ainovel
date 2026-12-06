import { MarkerType, type Edge, type Node } from "@xyflow/react";

import type { GraphEdge, GraphNode } from "@/lib/types";

export const NODE_LIMIT = 300;

export function shouldWarnNodeCount(count: number): boolean {
  return count > NODE_LIMIT;
}

export function toFlowNodes(nodes: GraphNode[]): Node[] {
  return nodes.map((node) => ({
    id: node.id,
    position: { x: node.x, y: node.y },
    data: { label: node.label, ...node.data },
    style: {
      width: 200,
      border: "1px solid #e7e0d5",
      borderRadius: 6,
      background: "#fffdf9",
      fontSize: 12,
      padding: 6,
    },
  }));
}

export function toFlowEdges(edges: GraphEdge[]): Edge[] {
  return edges.map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    label: edge.label,
    type: "smoothstep",
    markerEnd: edge.directed ? { type: MarkerType.ArrowClosed } : undefined,
    style: { strokeWidth: Math.max(1, Math.min(edge.strength, 5)) },
    data: { relation_type: edge.type, ...edge.data },
  }));
}
