import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ChapterTree } from "@/components/writing/chapter-tree";
import type { Chapter, OutlineNode } from "@/lib/types";

const nodes: OutlineNode[] = [
  {
    id: "act",
    project_id: "p",
    parent_id: null,
    kind: "act",
    title: "第一幕",
    summary: "",
    order_index: 1,
    status: "planned",
    version: 1,
    created_at: "",
    updated_at: "",
  },
  {
    id: "chapter-node",
    project_id: "p",
    parent_id: "act",
    kind: "chapter",
    title: "第一章 雪夜",
    summary: "",
    order_index: 1,
    status: "planned",
    version: 1,
    created_at: "",
    updated_at: "",
  },
];

const chapters: Chapter[] = [
  {
    id: "chapter-1",
    project_id: "p",
    outline_node_id: "chapter-node",
    title: "第一章 雪夜",
    summary: "",
    status: "drafted",
    target_words: 3000,
    style_guide_json: {},
    approved_version_id: null,
    created_at: "",
    updated_at: "",
  },
];

describe("ChapterTree", () => {
  it("renders outline chapters with writing status", () => {
    const onSelect = vi.fn();
    render(
      <ChapterTree
        nodes={nodes}
        chapters={chapters}
        selectedId={null}
        onSelect={onSelect}
      />,
    );
    expect(screen.getByText("第一章 雪夜")).toBeInTheDocument();
    expect(screen.getByText("已出草稿")).toBeInTheDocument();
    fireEvent.click(screen.getByText("第一章 雪夜"));
    expect(onSelect).toHaveBeenCalledWith("chapter-node");
  });
});
