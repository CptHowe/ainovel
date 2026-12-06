import type { Entity, EntityType, OutlineNode } from "@/lib/types";

export type EntityGroups = Record<EntityType, Entity[]>;

const EMPTY_GROUPS: EntityGroups = {
  character: [],
  location: [],
  faction: [],
  item: [],
  rule: [],
  concept: [],
};

export function groupEntities(entities: Entity[]): EntityGroups {
  const groups: EntityGroups = {
    character: [...EMPTY_GROUPS.character],
    location: [...EMPTY_GROUPS.location],
    faction: [...EMPTY_GROUPS.faction],
    item: [...EMPTY_GROUPS.item],
    rule: [...EMPTY_GROUPS.rule],
    concept: [...EMPTY_GROUPS.concept],
  };
  for (const entity of entities) {
    groups[entity.type].push(entity);
  }
  return groups;
}

export interface OutlineTreeNode extends OutlineNode {
  children: OutlineTreeNode[];
}

function sortNodes(nodes: OutlineTreeNode[]): void {
  nodes.sort((a, b) => {
    if (a.order_index !== b.order_index) {
      return a.order_index - b.order_index;
    }
    return a.title.localeCompare(b.title, "zh-CN");
  });
  for (const node of nodes) {
    sortNodes(node.children);
  }
}

export function buildOutlineTree(nodes: OutlineNode[]): OutlineTreeNode[] {
  const map = new Map<string, OutlineTreeNode>();
  for (const node of nodes) {
    map.set(node.id, { ...node, children: [] });
  }
  const roots: OutlineTreeNode[] = [];
  for (const node of map.values()) {
    const parent = node.parent_id ? map.get(node.parent_id) : undefined;
    if (parent) {
      parent.children.push(node);
    } else {
      roots.push(node);
    }
  }
  sortNodes(roots);
  return roots;
}
