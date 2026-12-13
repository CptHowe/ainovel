"use client";

import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  Badge,
  Button,
  Input,
  Label,
  Select,
  Tabs,
  Textarea,
} from "@/components/ui";
import { api } from "@/lib/api";
import type {
  Bible,
  Entity,
  EntityInput,
  EntityType,
  EventInput,
  OutlineKind,
  OutlineNodeInput,
  RelationInput,
  TimePrecision,
} from "@/lib/types";

const TABS = [
  { value: "entities", label: "实体" },
  { value: "relations", label: "关系" },
  { value: "events", label: "事件" },
  { value: "outline", label: "大纲" },
];

const ENTITY_TYPES: Array<{ value: EntityType; label: string }> = [
  { value: "character", label: "人物" },
  { value: "location", label: "地点" },
  { value: "faction", label: "势力" },
  { value: "item", label: "物品" },
  { value: "rule", label: "规则" },
  { value: "concept", label: "概念" },
];

const TIME_PRECISIONS: Array<{ value: TimePrecision; label: string }> = [
  { value: "year", label: "年" },
  { value: "month", label: "月" },
  { value: "day", label: "日" },
  { value: "fuzzy", label: "模糊" },
  { value: "unknown", label: "未知" },
];

const OUTLINE_KINDS: Array<{ value: OutlineKind; label: string }> = [
  { value: "act", label: "幕" },
  { value: "volume", label: "卷" },
  { value: "chapter", label: "章" },
  { value: "scene", label: "场景" },
];

function parseAttributes(text: string): Record<string, unknown> {
  if (!text.trim()) {
    return {};
  }
  const value: unknown = JSON.parse(text);
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("属性必须是 JSON 对象");
  }
  return value as Record<string, unknown>;
}

function errorMessage(error: unknown): string | null {
  if (!error) {
    return null;
  }
  return error instanceof Error ? error.message : "操作失败";
}

export function BibleEditor({
  projectId,
  bible,
  onChanged,
}: {
  projectId: string;
  bible: Bible;
  onChanged: () => void;
}) {
  const [tab, setTab] = useState("entities");
  return (
    <div>
      <Tabs value={tab} onChange={setTab} items={TABS} />
      {tab === "entities" ? (
        <EntityPanel projectId={projectId} entities={bible.entities} onChanged={onChanged} />
      ) : null}
      {tab === "relations" ? (
        <RelationPanel
          projectId={projectId}
          entities={bible.entities}
          relations={bible.relations}
          onChanged={onChanged}
        />
      ) : null}
      {tab === "events" ? (
        <EventPanel
          projectId={projectId}
          entities={bible.entities}
          events={bible.events}
          onChanged={onChanged}
        />
      ) : null}
      {tab === "outline" ? (
        <OutlinePanel
          projectId={projectId}
          outline={bible.outline}
          onChanged={onChanged}
        />
      ) : null}
    </div>
  );
}

function EntityPanel({
  projectId,
  entities,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  onChanged: () => void;
}) {
  const [type, setType] = useState<EntityType>("character");
  const [name, setName] = useState("");
  const [summary, setSummary] = useState("");
  const [attributesText, setAttributesText] = useState("{}");
  const [localError, setLocalError] = useState<string | null>(null);

  const createEntity = useMutation({
    mutationFn: (input: EntityInput) => api.createEntity(projectId, input),
    onSuccess: () => {
      setName("");
      setSummary("");
      setAttributesText("{}");
      onChanged();
    },
  });
  const deleteEntity = useMutation({
    mutationFn: (entityId: string) => api.deleteEntity(projectId, entityId),
    onSuccess: onChanged,
  });
  const toggleStatus = useMutation({
    mutationFn: (entity: Entity) =>
      api.updateEntity(projectId, entity.id, {
        version: entity.version,
        status: entity.status === "draft" ? "confirmed" : "draft",
      }),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) {
      setLocalError("请输入实体名称");
      return;
    }
    try {
      const attributes = parseAttributes(attributesText);
      setLocalError(null);
      createEntity.mutate({
        type,
        name: name.trim(),
        summary,
        attributes_json: attributes,
        aliases_json: [],
        status: "draft",
      });
    } catch (error) {
      setLocalError(errorMessage(error));
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[240px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="entity-form">
        <div>
          <Label htmlFor="entity-type">类型</Label>
          <Select
            id="entity-type"
            value={type}
            onChange={(event) => setType(event.target.value as EntityType)}
          >
            {ENTITY_TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="entity-name">名称</Label>
          <Input
            id="entity-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="沈砚"
          />
        </div>
        <div>
          <Label htmlFor="entity-summary">简介</Label>
          <Textarea
            id="entity-summary"
            rows={2}
            value={summary}
            onChange={(event) => setSummary(event.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="entity-attributes">属性 JSON</Label>
          <Textarea
            id="entity-attributes"
            rows={4}
            value={attributesText}
            onChange={(event) => setAttributesText(event.target.value)}
          />
        </div>
        {localError ? <p className="text-sm text-red-700">{localError}</p> : null}
        {createEntity.error ? (
          <p className="text-sm text-red-700">{errorMessage(createEntity.error)}</p>
        ) : null}
        <Button type="submit" disabled={createEntity.isPending}>
          新增实体
        </Button>
      </form>

      <div className="space-y-2">
        {deleteEntity.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteEntity.error)}</p>
        ) : null}
        {toggleStatus.error ? (
          <p className="text-sm text-red-700">{errorMessage(toggleStatus.error)}</p>
        ) : null}
        {entities.length === 0 ? (
          <p className="text-sm text-muted">暂无实体。</p>
        ) : null}
        {entities.map((entity) => (
          <div
            key={entity.id}
            className="rounded-md border border-line bg-white/60 p-3"
          >
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
              <span className="font-medium">{entity.name}</span>
              <Badge>{entity.type}</Badge>
              <Badge tone={entity.status === "confirmed" ? "success" : "neutral"}>
                {entity.status === "confirmed" ? "已确认" : "草案"}
              </Badge>
              <span className="text-xs text-muted">v{entity.version}</span>
            </p>
            <p className="mt-1 truncate text-xs text-muted">{entity.summary || "无简介"}</p>
            <div className="mt-2 flex justify-end gap-1">
              <Button
                variant="ghost"
                className="h-7 px-2 text-xs"
                onClick={() => toggleStatus.mutate(entity)}
                disabled={toggleStatus.isPending}
              >
                {entity.status === "draft" ? "确认" : "改回草案"}
              </Button>
              <Button
                variant="ghost"
                className="h-7 px-2 text-xs"
                onClick={() => deleteEntity.mutate(entity.id)}
                disabled={deleteEntity.isPending}
              >
                删除
              </Button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RelationPanel({
  projectId,
  entities,
  relations,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  relations: Bible["relations"];
  onChanged: () => void;
}) {
  const [sourceId, setSourceId] = useState("");
  const [targetId, setTargetId] = useState("");
  const [type, setType] = useState("knows");
  const [label, setLabel] = useState("");
  const [strength, setStrength] = useState(3);
  const [directed, setDirected] = useState(false);

  const createRelation = useMutation({
    mutationFn: (input: RelationInput) => api.createRelation(projectId, input),
    onSuccess: () => {
      setLabel("");
      onChanged();
    },
  });
  const deleteRelation = useMutation({
    mutationFn: (relationId: string) => api.deleteRelation(projectId, relationId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!sourceId || !targetId) {
      return;
    }
    createRelation.mutate({
      source_id: sourceId,
      target_id: targetId,
      type,
      label,
      strength,
      directed,
      attributes_json: {},
      status: "draft",
    });
  }

  const nameById = new Map(entities.map((entity) => [entity.id, entity.name]));

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[240px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="relation-form">
        <div>
          <Label htmlFor="relation-source">起点实体</Label>
          <Select
            id="relation-source"
            value={sourceId}
            onChange={(event) => setSourceId(event.target.value)}
          >
            <option value="">请选择</option>
            {entities.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name} ({entity.type})
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="relation-target">终点实体</Label>
          <Select
            id="relation-target"
            value={targetId}
            onChange={(event) => setTargetId(event.target.value)}
          >
            <option value="">请选择</option>
            {entities.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name} ({entity.type})
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="relation-type">关系类型</Label>
          <Input
            id="relation-type"
            value={type}
            onChange={(event) => setType(event.target.value)}
            placeholder="kinship / ally / route"
          />
        </div>
        <div>
          <Label htmlFor="relation-label">展示名</Label>
          <Input
            id="relation-label"
            value={label}
            onChange={(event) => setLabel(event.target.value)}
          />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="relation-strength">强度 (1-5)</Label>
            <Input
              id="relation-strength"
              type="number"
              min={1}
              max={5}
              value={strength}
              onChange={(event) => setStrength(Number(event.target.value))}
            />
          </div>
          <label className="mt-6 flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={directed}
              onChange={(event) => setDirected(event.target.checked)}
            />
            有向
          </label>
        </div>
        {createRelation.error ? (
          <p className="text-sm text-red-700">{errorMessage(createRelation.error)}</p>
        ) : null}
        <Button type="submit" disabled={createRelation.isPending}>
          新增关系
        </Button>
      </form>

      <div className="space-y-2">
        {deleteRelation.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteRelation.error)}</p>
        ) : null}
        {relations.length === 0 ? <p className="text-sm text-muted">暂无关系。</p> : null}
        {relations.map((relation) => (
          <div
            key={relation.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-white/60 p-3 text-sm"
          >
            <span className="min-w-0 break-words">
              {nameById.get(relation.source_id) ?? relation.source_id} →{" "}
              {nameById.get(relation.target_id) ?? relation.target_id}{" "}
              <Badge>{relation.type}</Badge>{" "}
              <span className="text-xs text-muted">强度 {relation.strength}</span>
            </span>
            <Button
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={() => deleteRelation.mutate(relation.id)}
              disabled={deleteRelation.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function EventPanel({
  projectId,
  entities,
  events,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  events: Bible["events"];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [timeLabel, setTimeLabel] = useState("");
  const [precision, setPrecision] = useState<TimePrecision>("year");
  const [sortStart, setSortStart] = useState("1");
  const [sortEnd, setSortEnd] = useState("");
  const [locationId, setLocationId] = useState("");
  const [importance, setImportance] = useState(3);
  const [participantId, setParticipantId] = useState("");

  const locations = entities.filter((entity) => entity.type === "location");
  const actors = entities.filter(
    (entity) => entity.type === "character" || entity.type === "faction",
  );

  const createEvent = useMutation({
    mutationFn: (input: EventInput) => api.createEvent(projectId, input),
    onSuccess: () => {
      setTitle("");
      setTimeLabel("");
      onChanged();
    },
  });
  const deleteEvent = useMutation({
    mutationFn: (eventId: string) => api.deleteEvent(projectId, eventId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    createEvent.mutate({
      title: title.trim(),
      time_label: timeLabel,
      time_precision: precision,
      time_sort_start: precision === "unknown" || sortStart === "" ? null : Number(sortStart),
      time_sort_end: sortEnd === "" ? null : Number(sortEnd),
      location_id: locationId || null,
      importance,
      participants: participantId
        ? [{ entity_id: participantId, role: "participant", note: "" }]
        : [],
    });
  }

  const nameById = new Map(entities.map((entity) => [entity.id, entity.name]));

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[240px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="event-form">
        <div>
          <Label htmlFor="event-title">标题</Label>
          <Input
            id="event-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="雪夜出城"
          />
        </div>
        <div>
          <Label htmlFor="event-time-label">时间标签</Label>
          <Input
            id="event-time-label"
            value={timeLabel}
            onChange={(event) => setTimeLabel(event.target.value)}
            placeholder="开元三年春"
          />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <div>
            <Label htmlFor="event-precision">精度</Label>
            <Select
              id="event-precision"
              value={precision}
              onChange={(event) => setPrecision(event.target.value as TimePrecision)}
            >
              {TIME_PRECISIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="event-start">排序起点</Label>
            <Input
              id="event-start"
              type="number"
              step="0.1"
              value={sortStart}
              onChange={(event) => setSortStart(event.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="event-end">排序终点</Label>
            <Input
              id="event-end"
              type="number"
              step="0.1"
              value={sortEnd}
              onChange={(event) => setSortEnd(event.target.value)}
            />
          </div>
        </div>
        <div>
          <Label htmlFor="event-location">地点</Label>
          <Select
            id="event-location"
            value={locationId}
            onChange={(event) => setLocationId(event.target.value)}
          >
            <option value="">无</option>
            {locations.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="event-participant">参与者</Label>
          <Select
            id="event-participant"
            value={participantId}
            onChange={(event) => setParticipantId(event.target.value)}
          >
            <option value="">无</option>
            {actors.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="event-importance">重要度 (1-5)</Label>
          <Input
            id="event-importance"
            type="number"
            min={1}
            max={5}
            value={importance}
            onChange={(event) => setImportance(Number(event.target.value))}
          />
        </div>
        {createEvent.error ? (
          <p className="text-sm text-red-700">{errorMessage(createEvent.error)}</p>
        ) : null}
        <Button type="submit" disabled={createEvent.isPending}>
          新增事件
        </Button>
      </form>

      <div className="space-y-2">
        {deleteEvent.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteEvent.error)}</p>
        ) : null}
        {events.length === 0 ? <p className="text-sm text-muted">暂无事件。</p> : null}
        {events.map((event) => (
          <div
            key={event.id}
            className="flex items-start justify-between gap-2 rounded-md border border-line bg-white/60 p-3 text-sm"
          >
            <div className="min-w-0">
              <p className="font-medium">{event.title}</p>
              <p className="text-xs text-muted">
                {event.time_label || "未标注时间"} · {event.time_precision} · 重要度 {event.importance}
                {event.location_id ? ` · ${nameById.get(event.location_id) ?? ""}` : ""}
              </p>
            </div>
            <Button
              variant="ghost"
              className="h-7 shrink-0 px-2 text-xs"
              onClick={() => deleteEvent.mutate(event.id)}
              disabled={deleteEvent.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function OutlinePanel({
  projectId,
  outline,
  onChanged,
}: {
  projectId: string;
  outline: Bible["outline"];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<OutlineKind>("act");
  const [parentId, setParentId] = useState("");

  const createNode = useMutation({
    mutationFn: (input: OutlineNodeInput) => api.createOutlineNode(projectId, input),
    onSuccess: () => {
      setTitle("");
      onChanged();
    },
  });
  const deleteNode = useMutation({
    mutationFn: (nodeId: string) => api.deleteOutlineNode(projectId, nodeId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    createNode.mutate({
      title: title.trim(),
      kind,
      parent_id: parentId || null,
    });
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[240px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="outline-form">
        <div>
          <Label htmlFor="outline-title">标题</Label>
          <Input
            id="outline-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="第一幕"
          />
        </div>
        <div>
          <Label htmlFor="outline-kind">层级</Label>
          <Select
            id="outline-kind"
            value={kind}
            onChange={(event) => setKind(event.target.value as OutlineKind)}
          >
            {OUTLINE_KINDS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="outline-parent">父节点</Label>
          <Select
            id="outline-parent"
            value={parentId}
            onChange={(event) => setParentId(event.target.value)}
          >
            <option value="">无（根节点）</option>
            {outline.map((node) => (
              <option key={node.id} value={node.id}>
                {node.title}
              </option>
            ))}
          </Select>
        </div>
        {createNode.error ? (
          <p className="text-sm text-red-700">{errorMessage(createNode.error)}</p>
        ) : null}
        <Button type="submit" disabled={createNode.isPending}>
          新增大纲节点
        </Button>
      </form>

      <div className="space-y-2">
        {deleteNode.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteNode.error)}</p>
        ) : null}
        {outline.length === 0 ? <p className="text-sm text-muted">暂无大纲。</p> : null}
        {outline.map((node) => (
          <div
            key={node.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-white/60 p-3 text-sm"
          >
            <span className="min-w-0 break-words">
              {node.title} <Badge>{node.kind}</Badge>{" "}
              <span className="text-xs text-muted">#{node.order_index}</span>
            </span>
            <Button
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={() => deleteNode.mutate(node.id)}
              disabled={deleteNode.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
