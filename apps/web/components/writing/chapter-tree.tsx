"use client";

import { Badge } from "@/components/ui";
import type { Chapter, OutlineNode } from "@/lib/types";

const STATUS_LABELS: Record<string, string> = {
  planned: "未生成",
  drafting: "生成中",
  drafted: "已出草稿",
  approved: "已定稿",
};

function flatten(
  nodes: OutlineNode[],
  all: OutlineNode[],
  depth = 0,
): Array<{ node: OutlineNode; depth: number }> {
  return nodes.flatMap((node) => [
    { node, depth },
    ...flatten(
      all.filter((item) => item.parent_id === node.id),
      all,
      depth + 1,
    ),
  ]);
}

export function ChapterTree({
  nodes,
  chapters,
  selectedId,
  onSelect,
}: {
  nodes: OutlineNode[];
  chapters: Chapter[];
  selectedId: string | null;
  onSelect: (outlineNodeId: string) => void;
}) {
  const roots = nodes.filter((node) => node.parent_id === null);
  const byOutline = new Map(
    chapters.map((chapter) => [chapter.outline_node_id, chapter]),
  );
  return (
    <div className="space-y-1.5 text-sm" data-testid="chapter-tree">
      {flatten(roots, nodes).map(({ node, depth }) => {
        const chapter = byOutline.get(node.id);
        if (node.kind !== "chapter") {
          return (
            <p
              key={node.id}
              className="pt-3 text-xs font-medium text-muted"
              style={{ paddingLeft: depth * 12 }}
            >
              {node.title}
            </p>
          );
        }
        return (
          <button
            key={node.id}
            type="button"
            onClick={() => onSelect(node.id)}
            className={`flex min-h-11 w-full items-center justify-between gap-2 rounded px-2 py-1.5 text-left sm:min-h-0 ${
              selectedId === node.id ? "bg-hover" : "hover:bg-hover/60"
            }`}
            style={{ paddingLeft: 8 + depth * 12 }}
          >
            <span className="truncate">{node.title}</span>
            <Badge tone={chapter?.status === "approved" ? "success" : "neutral"}>
              {STATUS_LABELS[chapter?.status ?? "planned"]}
            </Badge>
          </button>
        );
      })}
    </div>
  );
}
