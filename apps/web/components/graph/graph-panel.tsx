"use client";

import { useQuery } from "@tanstack/react-query";
import { applyNodeChanges, type Edge, type Node, type NodeChange } from "@xyflow/react";
import ELK from "elkjs/lib/elk.bundled.js";
import dynamic from "next/dynamic";
import { useEffect, useState, type MouseEvent as ReactMouseEvent } from "react";

import { Badge, Button, Input, Select, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import {
  NODE_LIMIT,
  shouldWarnNodeCount,
  toFlowEdges,
  toFlowNodes,
} from "@/lib/graph";
import type { GraphEdge, GraphNode, GraphQuery, GraphView } from "@/lib/types";

const FlowCanvas = dynamic(
  () => import("@/components/graph/flow-canvas").then((module) => module.FlowCanvas),
  { ssr: false, loading: () => <div className="h-[560px] text-sm text-muted">加载画布…</div> },
);

async function layoutGraph(
  nodes: GraphNode[],
  edges: GraphEdge[],
  view: GraphView,
): Promise<GraphNode[]> {
  if (nodes.length === 0) {
    return nodes;
  }
  const elk = new ELK();
  const result = await elk.layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": view === "timeline" ? "RIGHT" : "DOWN",
      "elk.spacing.nodeNode": "70",
      "elk.layered.spacing.nodeNodeBetweenLayers": "120",
    },
    children: nodes.map((node) => ({ id: node.id, width: 210, height: 64 })),
    edges: edges.map((edge) => ({ id: edge.id, sources: [edge.source], targets: [edge.target] })),
  });
  const positions = new Map(
    (result.children ?? []).map((child) => [
      child.id,
      { x: child.x ?? 0, y: child.y ?? 0 },
    ]),
  );
  return nodes.map((node) => {
    const position = positions.get(node.id);
    return position ? { ...node, ...position } : node;
  });
}

export function GraphPanel({
  projectId,
  volumes,
}: {
  projectId: string;
  volumes: Array<{ id: string; title: string }>;
}) {
  const [view, setView] = useState<GraphView>("timeline");
  const [sort, setSort] = useState<"story" | "narrative">("story");
  const [volumeId, setVolumeId] = useState("");
  const [entityType, setEntityType] = useState("");
  const [relationType, setRelationType] = useState("");
  const [status, setStatus] = useState("");
  const [flowNodes, setFlowNodes] = useState<Node[]>([]);
  const [flowEdges, setFlowEdges] = useState<Edge[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [rendering, setRendering] = useState(false);

  const query: GraphQuery = {
    view,
    ...(view === "timeline" ? { sort } : {}),
    ...(view === "timeline" && volumeId ? { volume_id: volumeId } : {}),
    ...(view === "world" && entityType ? { entity_type: entityType as GraphQuery["entity_type"] } : {}),
    ...(view === "world" && relationType ? { relation_type: relationType } : {}),
    ...(view !== "timeline" && status ? { status: status as GraphQuery["status"] } : {}),
  };

  const graph = useQuery({
    queryKey: ["graph", projectId, query],
    queryFn: () => api.getGraph(projectId, query),
  });

  useEffect(() => {
    if (!graph.data) {
      return;
    }
    let cancelled = false;
    async function run() {
      const data = graph.data!;
      let nodes = data.nodes;
      if (!data.meta.layout_saved && !data.meta.over_limit) {
        setRendering(true);
        nodes = await layoutGraph(data.nodes, data.edges, view);
        void api
          .saveLayout(
            projectId,
            view,
            nodes.map((node) => ({ node_id: node.id, x: node.x, y: node.y })),
          )
          .catch(() => undefined);
      }
      if (!cancelled) {
        setFlowNodes(toFlowNodes(nodes));
        setFlowEdges(toFlowEdges(data.edges));
        setRendering(false);
      }
    }
    void run();
    return () => {
      cancelled = true;
    };
  }, [graph.data, projectId, view]);

  async function relayout() {
    if (!graph.data) {
      return;
    }
    setRendering(true);
    const nodes = await layoutGraph(graph.data.nodes, graph.data.edges, view);
    setFlowNodes(toFlowNodes(nodes));
    void api.saveLayout(
      projectId,
      view,
      nodes.map((node) => ({ node_id: node.id, x: node.x, y: node.y })),
    );
    setRendering(false);
  }

  function handleNodeDragStop(_event: ReactMouseEvent, node: Node) {
    const updated = flowNodes.map((current) =>
      current.id === node.id ? { ...current, position: node.position } : current,
    );
    setFlowNodes(updated);
    void api
      .saveLayout(
        projectId,
        view,
        updated.map((current) => ({
          node_id: current.id,
          x: current.position.x,
          y: current.position.y,
        })),
      )
      .catch(() => undefined);
  }

  return (
    <div className="space-y-2" data-testid="graph-panel">
      <Tabs
        value={view}
        onChange={(next) => {
          setView(next as GraphView);
          setSelected(null);
        }}
        items={[
          { value: "timeline", label: "时间线" },
          { value: "world", label: "世界观" },
          { value: "map", label: "地点" },
        ]}
      />

      {view === "timeline" ? (
        <div className="flex flex-wrap gap-1">
          <Button
            variant={sort === "story" ? "primary" : "outline"}
            onClick={() => setSort("story")}
          >
            故事时间
          </Button>
          <Button
            variant={sort === "narrative" ? "primary" : "outline"}
            onClick={() => setSort("narrative")}
          >
            叙事顺序
          </Button>
          <Select
            aria-label="按卷筛选"
            value={volumeId}
            onChange={(event) => setVolumeId(event.target.value)}
          >
            <option value="">全部卷</option>
            {volumes.map((volume) => (
              <option key={volume.id} value={volume.id}>
                {volume.title}
              </option>
            ))}
          </Select>
        </div>
      ) : null}

      {view === "world" ? (
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-3">
          <Select value={entityType} onChange={(event) => setEntityType(event.target.value)}>
            <option value="">全部类型</option>
            <option value="character">人物</option>
            <option value="faction">势力</option>
            <option value="item">物品</option>
            <option value="rule">规则</option>
            <option value="concept">概念</option>
          </Select>
          <Input
            placeholder="关系类型"
            value={relationType}
            onChange={(event) => setRelationType(event.target.value)}
          />
          <Select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">全部状态</option>
            <option value="draft">草案</option>
            <option value="confirmed">已确认</option>
          </Select>
        </div>
      ) : null}

      {view === "map" ? (
        <Select value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">全部状态</option>
          <option value="draft">草案</option>
          <option value="confirmed">已确认</option>
        </Select>
      ) : null}

      <div className="flex items-center justify-between">
        <p className="text-xs text-muted">
          {graph.data ? `${graph.data.meta.node_count} 节点 / ${graph.data.meta.edge_count} 边` : ""}
        </p>
        <Button variant="outline" onClick={relayout} disabled={!graph.data || rendering}>
          {rendering ? "布局中…" : "重新布局"}
        </Button>
      </div>

      {graph.data && shouldWarnNodeCount(graph.data.meta.node_count) ? (
        <p className="rounded-md bg-warning/10 p-2 text-xs text-warning">
          节点超过 {NODE_LIMIT} 个，请先筛选或聚簇，避免浏览器卡顿。
        </p>
      ) : null}
      {rendering ? <p className="text-xs text-muted">正在自动布局…</p> : null}
      {graph.isError ? (
        <p className="text-sm text-danger">图谱加载失败：{graph.error.message}</p>
      ) : null}
      {graph.data && graph.data.nodes.length === 0 ? (
        <p className="text-sm text-muted">当前视图暂无节点，请先补充设定。</p>
      ) : null}

      <p className="text-xs text-muted sm:hidden">单指拖动，双指缩放</p>
      <FlowCanvas
        nodes={flowNodes}
        edges={flowEdges}
        onNodesChange={(changes: NodeChange[]) =>
          setFlowNodes((current) => applyNodeChanges(changes, current))
        }
        onNodeClick={(_event, node) => setSelected({ id: node.id, ...node.data })}
        onNodeDragStop={handleNodeDragStop}
      />

      {selected ? (
        <div className="rounded-md border border-line bg-surface/70 p-2 text-xs">
          <div className="mb-1 flex items-center justify-between">
            <span className="font-medium">{String(selected.label ?? selected.id)}</span>
            <Button variant="ghost" onClick={() => setSelected(null)}>
              关闭
            </Button>
          </div>
          <pre className="max-h-40 overflow-auto">{JSON.stringify(selected, null, 2)}</pre>
        </div>
      ) : null}
      {graph.data ? (
        <Badge tone={graph.data.meta.layout_saved ? "success" : "neutral"}>
          {graph.data.meta.layout_saved ? "布局已保存" : "自动布局"}
        </Badge>
      ) : null}
    </div>
  );
}
