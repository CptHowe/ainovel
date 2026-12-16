"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { PatchCard } from "@/components/chat/patch-card";
import { LLMConfigDialog } from "@/components/llm-config-dialog";
import { MobileNav } from "@/components/mobile-nav";
import { ChapterTree } from "@/components/writing/chapter-tree";
import { ManuscriptPanel } from "@/components/writing/manuscript-panel";
import { QualityReport, type Review } from "@/components/writing/quality-report";
import { RunPanel } from "@/components/writing/run-panel";
import { ScenePlanEditor } from "@/components/writing/scene-plan-editor";
import { api } from "@/lib/api";
import type { Bible, Chapter } from "@/lib/types";

export function WritingWorkbench({
  projectId,
  bible,
  initialChapters,
}: {
  projectId: string;
  bible: Bible;
  initialChapters: Chapter[];
}) {
  const queryClient = useQueryClient();
  const chaptersQuery = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
    initialData: initialChapters,
  });
  const chapterNodes = useMemo(
    () => bible.outline.filter((node) => node.kind === "chapter"),
    [bible.outline],
  );
  const [selected, setSelected] = useState<string | null>(
    chapterNodes[0]?.id ?? null,
  );
  const selectedChapter = chaptersQuery.data?.find(
    (chapter) => chapter.outline_node_id === selected,
  );
  const detail = useQuery({
    queryKey: ["chapter", selectedChapter?.id],
    queryFn: () => api.getChapter(selectedChapter!.id),
    enabled: Boolean(selectedChapter),
  });
  const latestVersionId = detail.data?.versions[0]?.id;
  const versionQuery = useQuery({
    queryKey: ["version", latestVersionId],
    queryFn: () => api.getVersion(latestVersionId!),
    enabled: Boolean(latestVersionId),
  });
  const latestVersion = versionQuery.data ?? null;
  const review =
    (latestVersion?.review_json as { critic?: Review } | undefined)?.critic ?? null;
  const create = useMutation({
    mutationFn: (outlineNodeId: string) => api.createChapter(projectId, outlineNodeId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
    },
  });
  const patchAction = useMutation({
    mutationFn: ({
      action,
      patchId,
      itemIds,
    }: {
      action: "accept" | "reject";
      patchId: string;
      itemIds: string[];
    }) =>
      action === "accept"
        ? api.acceptPatch(patchId, itemIds)
        : api.rejectPatch(patchId, itemIds),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["chapter"] });
      void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
      void queryClient.invalidateQueries({ queryKey: ["bible", projectId] });
      void queryClient.invalidateQueries({ queryKey: ["version"] });
    },
  });

  return (
    <main className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-paper/85 px-4 py-3 backdrop-blur supports-[backdrop-filter]:bg-paper/70 sm:px-6 sm:py-4">
        <div className="mx-auto flex max-w-[1600px] flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">
              ← 返回圣经
            </Link>
            <h1 className="mt-1 truncate font-serif text-2xl">{bible.project.title} · 写作</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
            <Link
              href={`/projects/${projectId}/style`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              文风库
            </Link>
            <Button
              variant="outline"
              onClick={() => {
                void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
                void queryClient.invalidateQueries({ queryKey: ["chapter"] });
              }}
            >
              刷新
            </Button>
            <LLMConfigDialog />
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] grid-cols-[minmax(0,1fr)] gap-5 p-4 pb-24 md:pb-5 lg:p-6 xl:grid-cols-[240px_minmax(0,1fr)_400px] 2xl:grid-cols-[260px_minmax(0,1fr)_440px]">
        <aside>
          <Card>
            <h2 className="mb-3 font-serif text-base">章节</h2>
            <ChapterTree
              nodes={bible.outline}
              chapters={chaptersQuery.data ?? []}
              selectedId={selected}
              onSelect={setSelected}
            />
            {selected && !selectedChapter ? (
              <Button
                className="mt-3 w-full"
                onClick={() => create.mutate(selected)}
                disabled={create.isPending}
              >
                创建本章
              </Button>
            ) : null}
            {create.error ? (
              <p className="mt-2 text-xs text-danger">{create.error.message}</p>
            ) : null}
          </Card>
        </aside>
        <section className="space-y-4">
          {detail.data ? (
            <>
              <ScenePlanEditor
                key={`plan-${detail.data.chapter.id}`}
                chapterId={detail.data.chapter.id}
                scenes={detail.data.scenes}
                onSaved={() => {
                  void queryClient.invalidateQueries({
                    queryKey: ["chapter", detail.data.chapter.id],
                  });
                }}
              />
              <ManuscriptPanel
                key={`manuscript-${detail.data.chapter.id}`}
                chapterId={detail.data.chapter.id}
                versions={detail.data.versions}
                version={latestVersion}
                onChanged={() => {
                  void queryClient.invalidateQueries({
                    queryKey: ["chapter", detail.data.chapter.id],
                  });
                  void queryClient.invalidateQueries({ queryKey: ["version"] });
                  void queryClient.invalidateQueries({
                    queryKey: ["chapters", projectId],
                  });
                }}
              />
            </>
          ) : (
            <Card>
              <p className="text-sm text-muted">选择或创建一个章节。</p>
            </Card>
          )}
        </section>
        <aside className="space-y-4">
          {detail.data ? (
            <>
              <RunPanel
                key={`run-${detail.data.chapter.id}`}
                chapter={detail.data.chapter}
                activeRunId={detail.data.active_run_id}
                onFinished={() => {
                  void queryClient.invalidateQueries({
                    queryKey: ["chapter", detail.data.chapter.id],
                  });
                  void queryClient.invalidateQueries({
                    queryKey: ["chapters", projectId],
                  });
                  void queryClient.invalidateQueries({ queryKey: ["version"] });
                }}
              />
              <QualityReport review={review} metrics={latestVersion?.metrics_json ?? {}} />
              {detail.data.latest_patch ? (
                <Card>
                  <h2 className="mb-3 font-serif text-base">本章补丁</h2>
                  <PatchCard
                    patch={detail.data.latest_patch}
                    busy={patchAction.isPending}
                    error={patchAction.error?.message ?? null}
                    onAccept={(itemIds) =>
                      patchAction.mutate({
                        action: "accept",
                        patchId: detail.data!.latest_patch!.id,
                        itemIds,
                      })
                    }
                    onReject={(itemIds) =>
                      patchAction.mutate({
                        action: "reject",
                        patchId: detail.data!.latest_patch!.id,
                        itemIds,
                      })
                    }
                  />
                </Card>
              ) : null}
            </>
          ) : (
            <Card>
              <p className="text-sm text-muted">生成与报告将在创建章节后可用。</p>
            </Card>
          )}
        </aside>
      </div>
      <MobileNav projectId={projectId} />
    </main>
  );
}
