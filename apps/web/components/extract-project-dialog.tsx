"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Badge, Button, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type {
  BibleExtraction,
  EntityType,
  ExtractionMergeResult,
  Project,
  ProjectExtractionPreview,
} from "@/lib/types";

const TYPE_LABELS: Record<EntityType, string> = {
  character: "人物",
  location: "地点",
  faction: "势力",
  item: "物品",
  rule: "规则",
  concept: "概念",
};

type PreviewExtraction = BibleExtraction | ProjectExtractionPreview;

function ExtractionPreview({
  extraction,
  onBack,
  onCommit,
  committing,
  commitLabel,
}: {
  extraction: PreviewExtraction;
  onBack: () => void;
  onCommit: () => void;
  committing: boolean;
  commitLabel: string;
}) {
  const groups = (Object.keys(TYPE_LABELS) as EntityType[])
    .map((type) => ({
      type,
      label: TYPE_LABELS[type],
      items: extraction.entities.filter((entity) => entity.type === type),
    }))
    .filter((group) => group.items.length > 0);
  const skippedEntities =
    "skipped_entities" in extraction ? extraction.skipped_entities : 0;
  const skippedRelations =
    "skipped_relations" in extraction ? extraction.skipped_relations : 0;

  return (
    <div className="mt-4 space-y-4">
      <div>
        <p className="text-xs text-muted">提取结果预览</p>
        <h3 className="mt-1 font-serif text-xl">{extraction.title}</h3>
        <div className="mt-1 flex flex-wrap gap-1">
          {extraction.genre ? <Badge>{extraction.genre}</Badge> : null}
          {extraction.theme ? <Badge tone="accent">主题：{extraction.theme}</Badge> : null}
          {extraction.tone ? <Badge>基调：{extraction.tone}</Badge> : null}
          {extraction.pov ? <Badge>视角：{extraction.pov}</Badge> : null}
        </div>
        <p className="mt-2 text-sm text-muted">{extraction.synopsis || "暂无简介"}</p>
        {skippedEntities > 0 || skippedRelations > 0 ? (
          <p className="mt-2 text-xs text-muted">
            已自动跳过 {skippedEntities} 个已有实体、{skippedRelations} 条已有关系。
          </p>
        ) : null}
      </div>

      {groups.length === 0 ? (
        <p className="text-sm text-muted">未提取到新的人物或世界观设定。</p>
      ) : null}
      {groups.map((group) => (
        <section key={group.type}>
          <h4 className="text-sm font-medium">
            {group.label}（{group.items.length}）
          </h4>
          <ul className="mt-1 space-y-1 text-sm">
            {group.items.map((item) => (
              <li
                key={`${group.type}-${item.name}`}
                className="rounded border border-line px-2 py-1"
              >
                <span className="font-medium">{item.name}</span>
                {item.aliases.length > 0 ? (
                  <span className="ml-1 text-xs text-muted">
                    （{item.aliases.join("、")}）
                  </span>
                ) : null}
                {item.summary ? (
                  <p className="text-xs text-muted">{item.summary}</p>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ))}

      <section>
        <h4 className="text-sm font-medium">关系（{extraction.relations.length}）</h4>
        {extraction.relations.length === 0 ? (
          <p className="mt-1 text-xs text-muted">未提取到新的实体关系。</p>
        ) : (
          <ul className="mt-1 space-y-1 text-sm">
            {extraction.relations.map((relation, index) => (
              <li key={`${relation.source}-${relation.target}-${relation.type}-${index}`}>
                {relation.source} {relation.directed ? "→" : "—"} {relation.target}
                <span className="ml-2 text-xs text-muted">
                  {relation.label || relation.type}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onBack} disabled={committing}>
          返回修改
        </Button>
        <Button onClick={onCommit} disabled={committing}>
          {committing ? "处理中…" : commitLabel}
        </Button>
      </div>
    </div>
  );
}

function ExtractForm({
  projectId,
  onChanged,
  onClose,
}: {
  projectId?: string;
  onChanged?: () => void;
  onClose: () => void;
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const [extraction, setExtraction] = useState<PreviewExtraction | null>(null);
  const [mergeResult, setMergeResult] = useState<ExtractionMergeResult | null>(null);
  const extract = useMutation({
    mutationFn: () =>
      projectId
        ? api.extractProjectBible(projectId, text.trim())
        : api.extractBible(text.trim()),
    onSuccess: (data) => setExtraction(data),
  });
  const commit = useMutation({
    mutationFn: (data: BibleExtraction): Promise<Project | ExtractionMergeResult> =>
      projectId
        ? api.mergeProjectExtraction(projectId, data)
        : api.createProjectFromExtraction(data),
    onSuccess: (result) => {
      if (projectId) {
        queryClient.invalidateQueries({ queryKey: ["bible", projectId] });
        queryClient.invalidateQueries({ queryKey: ["graph", projectId] });
        queryClient.invalidateQueries({ queryKey: ["projects"] });
        onChanged?.();
        setMergeResult(result as ExtractionMergeResult);
        return;
      }
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
      onClose();
      router.push(`/projects/${(result as Project).id}`);
    },
  });
  const error = extract.error?.message ?? commit.error?.message ?? null;

  if (mergeResult) {
    const skipped = mergeResult.skipped_entities + mergeResult.skipped_relations;
    return (
      <div className="mt-4 space-y-3">
        <h2 className="font-serif text-lg">已吸收新设定</h2>
        <p className="text-sm">
          新增 {mergeResult.added_entities} 个实体、{mergeResult.added_relations} 条关系
          {skipped > 0
            ? `；跳过 ${mergeResult.skipped_entities} 个已有实体、${mergeResult.skipped_relations} 条已有关系`
            : ""}
        </p>
        {mergeResult.updated_fields.length > 0 ? (
          <p className="text-xs text-muted">
            已补充项目字段：{mergeResult.updated_fields.join("、")}
          </p>
        ) : null}
        <div className="flex justify-end">
          <Button onClick={onClose}>完成</Button>
        </div>
      </div>
    );
  }

  if (extraction) {
    return (
      <>
        {error ? <p className="mt-3 text-sm text-danger">{error}</p> : null}
        <ExtractionPreview
          extraction={extraction}
          onBack={() => {
            commit.reset();
            setExtraction(null);
          }}
          onCommit={() => commit.mutate(extraction)}
          committing={commit.isPending}
          commitLabel={projectId ? "确认吸收设定" : "确认创建项目"}
        />
      </>
    );
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (text.trim() && !extract.isPending) {
          extract.mutate();
        }
      }}
    >
      <h2 className="font-serif text-lg">
        {projectId ? "从文字吸收新设定" : "从文字提取项目"}
      </h2>
      <p className="mt-1 text-xs text-muted">
        {projectId
          ? "粘贴新的故事正文、大纲或设定文字，AI 会提取尚未收录的实体与关系并补充空缺信息。"
          : "粘贴故事正文、大纲或设定文字，AI 会整理书名、简介、人物关系与世界观。"}
      </p>
      <div className="mt-4">
        <Label htmlFor="extract-text">小说文字</Label>
        <Textarea
          id="extract-text"
          rows={10}
          maxLength={20000}
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="粘贴故事正文、大纲或设定文字…"
        />
        <p className="mt-1 text-right text-xs text-muted">{text.length} / 20000</p>
      </div>
      {extract.isPending ? (
        <p className="mt-2 text-xs text-muted">AI 正在整理设定，可能需要几十秒…</p>
      ) : null}
      {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>
          取消
        </Button>
        <Button type="submit" disabled={extract.isPending || !text.trim()}>
          {extract.isPending ? "提取中…" : "提取设定"}
        </Button>
      </div>
    </form>
  );
}

export function ExtractProjectDialog({
  projectId,
  onChanged,
}: {
  projectId?: string;
  onChanged?: () => void;
} = {}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        从文字提取
      </Button>
      {open ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-label="从文字提取项目"
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-line bg-paper p-5 shadow-xl"
          >
            <ExtractForm
              projectId={projectId}
              onChanged={onChanged}
              onClose={() => setOpen(false)}
            />
          </div>
        </div>
      ) : null}
    </>
  );
}
