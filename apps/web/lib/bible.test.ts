import { describe, expect, it } from "vitest";

import { buildOutlineTree, groupEntities } from "@/lib/bible";
import type { Entity, OutlineNode } from "@/lib/types";

function outline(partial: Partial<OutlineNode> & Pick<OutlineNode, "id" | "title">): OutlineNode {
  return {
    project_id: "p1",
    parent_id: null,
    kind: "act",
    summary: "",
    order_index: 0,
    status: "planned",
    version: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...partial,
  };
}

describe("buildOutlineTree", () => {
  it("按父子关系与 order_index 排序", () => {
    const nodes = [
      outline({ id: "a", title: "第一幕" }),
      outline({ id: "b", title: "第二卷", parent_id: "a", kind: "volume", order_index: 2 }),
      outline({ id: "c", title: "第一卷", parent_id: "a", kind: "volume", order_index: 1 }),
      outline({ id: "d", title: "第一章", parent_id: "c", kind: "chapter", order_index: 1 }),
    ];
    const tree = buildOutlineTree(nodes);
    expect(tree[0].children.map((node) => node.title)).toEqual(["第一卷", "第二卷"]);
    expect(tree[0].children[0].children[0].title).toBe("第一章");
  });

  it("孤立节点作为根节点", () => {
    const tree = buildOutlineTree([outline({ id: "x", title: "孤儿", parent_id: "missing" })]);
    expect(tree).toHaveLength(1);
    expect(tree[0].title).toBe("孤儿");
  });
});

describe("groupEntities", () => {
  it("按类型分组", () => {
    const entities = [
      { type: "character", name: "甲" },
      { type: "location", name: "边城" },
      { type: "character", name: "乙" },
    ] as Entity[];
    const groups = groupEntities(entities);
    expect(groups.character.map((item) => item.name)).toEqual(["甲", "乙"]);
    expect(groups.location.map((item) => item.name)).toEqual(["边城"]);
    expect(groups.faction).toEqual([]);
  });
});
