"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { BibleEditor } from "@/components/bible-editor";
import { ChatPanel } from "@/components/chat/chat-panel";
import { ExportFiles } from "@/components/export-files";
import { ExtractProjectDialog } from "@/components/extract-project-dialog";
import { GraphPanel } from "@/components/graph/graph-panel";
import { LLMConfigDialog } from "@/components/llm-config-dialog";
import { MobileNav } from "@/components/mobile-nav";
import { Badge, Button, Card, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { buildOutlineTree, groupEntities } from "@/lib/bible";
import type { Bible } from "@/lib/types";

const TYPE_LABELS: Record<string, string> = {
  character: "人物",
  location: "地点",
  faction: "势力",
  item: "物品",
  rule: "规则",
  concept: "概念",
};

export function Workbench({ projectId, bible }: { projectId: string; bible: Bible }) {
  const queryClient = useQueryClient();
  const [rightTab, setRightTab] = useState("graph");
  const [exportPath, setExportPath] = useState<string | null>(null);
  const exportProject = useMutation({
    mutationFn: (format: "markdown" | "json") => api.exportProject(projectId, format),
    onSuccess: (result) => {
      setExportPath(result.path);
      void queryClient.invalidateQueries({ queryKey: ["export-files", projectId] });
    },
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["bible", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["graph", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["projects"] });
  }

  const groups = groupEntities(bible.entities);
  const outlineTree = buildOutlineTree(bible.outline);
  const exportFilename = exportPath?.split(/[\\/]/).pop() ?? "";

  return (
    <main className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-paper/85 px-4 py-3 backdrop-blur supports-[backdrop-filter]:bg-paper/70 sm:px-6 sm:py-4">
        <div className="mx-auto flex max-w-[1600px] flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <Link href="/" className="text-xs text-muted hover:text-ink">
              ← 返回项目列表
            </Link>
            <h1 className="mt-1 truncate font-serif text-2xl">{bible.project.title}</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
            <Link
              href={`/projects/${projectId}/write`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              进入写作
            </Link>
            <Link
              href={`/projects/${projectId}/style`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              文风
            </Link>
            {exportFilename ? (
              <a
                data-testid="export-result"
                href={`/api/projects/${projectId}/export/download/${encodeURIComponent(exportFilename)}`}
                download={exportFilename}
                className="max-w-[240px] truncate text-xs text-accent underline"
              >
                {exportFilename}
              </a>
            ) : null}
            {exportProject.error ? (
              <span className="text-xs text-danger">{exportProject.error.message}</span>
            ) : null}
            <Button
              variant="outline"
              onClick={() => exportProject.mutate("markdown")}
              disabled={exportProject.isPending}
            >
              导出 Markdown
            </Button>
            <Button
              variant="outline"
              onClick={() => exportProject.mutate("json")}
              disabled={exportProject.isPending}
            >
              导出 JSON
            </Button>
            <Badge tone="accent">完整度 {bible.completeness.overall}%</Badge>
            <ExtractProjectDialog projectId={projectId} onChanged={refresh} />
            <LLMConfigDialog />
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1600px] grid-cols-[minmax(0,1fr)] gap-5 p-4 pb-24 md:pb-5 lg:p-6 xl:grid-cols-[240px_minmax(0,1fr)_400px] 2xl:grid-cols-[260px_minmax(0,1fr)_440px]">
        <aside className="space-y-4">
          <Card>
            <h2 className="mb-3 font-serif text-base">完整度</h2>
            <div className="mb-3 h-2 overflow-hidden rounded-full bg-line">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${bible.completeness.overall}%` }}
              />
            </div>
            <ul className="space-y-1 text-xs">
              {bible.completeness.sections.map((section) => (
                <li key={section.key} className="flex items-center justify-between">
                  <span className={section.done ? "text-ink" : "text-muted"}>
                    {section.label}
                  </span>
                  <span className="tabular-nums text-muted">
                    {Math.round(section.score * 100)}%
                  </span>
                </li>
              ))}
            </ul>
          </Card>

          <ExportFiles projectId={projectId} />

          <Card>
            <h2 className="mb-3 font-serif text-base">设定树</h2>
            <div className="space-y-3 text-sm">
              {(Object.keys(groups) as Array<keyof typeof groups>).map((type) => (
                <section key={type}>
                  <p className="mb-1 flex items-center justify-between text-xs text-muted">
                    <span>{TYPE_LABELS[type]}</span>
                    <span>{groups[type].length}</span>
                  </p>
                  <ul className="space-y-0.5">
                    {groups[type].map((entity) => (
                      <li key={entity.id} className="truncate">
                        {entity.name}
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
              <section>
                <p className="mb-1 text-xs text-muted">大纲</p>
                <ul className="space-y-0.5">
                  {outlineTree.map((node) => (
                    <li key={node.id} className="truncate">
                      {node.title}
                      <span className="ml-1 text-xs text-muted">({node.kind})</span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          </Card>
        </aside>

        <section className="min-w-0">
          <Card>
            <h2 className="mb-3 font-serif text-lg">小说圣经</h2>
            <BibleEditor projectId={projectId} bible={bible} onChanged={refresh} />
          </Card>
        </section>

        <aside>
          <Card>
            <Tabs
              value={rightTab}
              onChange={setRightTab}
              items={[
                { value: "graph", label: "图谱" },
                { value: "chat", label: "AI 对话" },
              ]}
            />
            {rightTab === "graph" ? (
              <GraphPanel
                projectId={projectId}
                volumes={bible.outline
                  .filter((node) => node.kind === "volume")
                  .map((node) => ({ id: node.id, title: node.title }))}
              />
            ) : (
              <ChatPanel projectId={projectId} onChanged={refresh} />
            )}
          </Card>
        </aside>
      </div>
      <MobileNav projectId={projectId} />
    </main>
  );
}
