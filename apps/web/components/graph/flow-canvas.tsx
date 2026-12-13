"use client";

import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
  type NodeChange,
} from "@xyflow/react";
import type { MouseEvent as ReactMouseEvent } from "react";

import "@xyflow/react/dist/style.css";

export function FlowCanvas({
  nodes,
  edges,
  onNodesChange,
  onNodeClick,
  onNodeDragStop,
}: {
  nodes: Node[];
  edges: Edge[];
  onNodesChange: (changes: NodeChange[]) => void;
  onNodeClick: (event: ReactMouseEvent, node: Node) => void;
  onNodeDragStop: (event: ReactMouseEvent, node: Node) => void;
}) {
  return (
    <div className="h-[420px] touch-none rounded-md border border-line bg-surface/60 sm:h-[560px]">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        onNodesChange={onNodesChange}
        onNodeClick={onNodeClick}
        onNodeDragStop={onNodeDragStop}
        nodesDraggable
        panOnScroll
        zoomOnPinch
        zoomOnDoubleClick
        preventScrolling
        minZoom={0.2}
        maxZoom={2}
      >
        <Background />
        <Controls />
        <MiniMap />
      </ReactFlow>
    </div>
  );
}
