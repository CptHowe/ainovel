"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { ChapterTree } from "@/components/writing/chapter-tree";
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
  const create = useMutation({
    mutationFn: (outlineNodeId: string) => api.createChapter(projectId, outlineNodeId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
    },
  });

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">
              ← 返回圣经
            </Link>
            <h1 className="mt-1 font-serif text-2xl">{bible.project.title} · 写作</h1>
          </div>
          <Button
            variant="outline"
            onClick={() => {
              void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
              void queryClient.invalidateQueries({ queryKey: ["chapter"] });
            }}
          >
            刷新
          </Button>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[260px_minmax(0,1fr)_420px]">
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
              <p className="mt-2 text-xs text-red-700">{create.error.message}</p>
            ) : null}
          </Card>
        </aside>
        <section className="space-y-4">
          {detail.data ? (
            <ScenePlanEditor
              chapterId={detail.data.chapter.id}
              scenes={detail.data.scenes}
              onSaved={() => {
                void queryClient.invalidateQueries({
                  queryKey: ["chapter", detail.data.chapter.id],
                });
              }}
            />
          ) : (
            <Card>
              <p className="text-sm text-muted">选择或创建一个章节。</p>
            </Card>
          )}
        </section>
        <aside className="space-y-4">
          <Card>
            <p className="text-sm text-muted">运行面板将在下一个任务接入。</p>
          </Card>
        </aside>
      </div>
    </main>
  );
}
