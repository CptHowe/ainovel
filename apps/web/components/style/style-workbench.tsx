"use client";

import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { SourcePanel } from "@/components/style/source-panel";
import { Card } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAsset, StyleSource } from "@/lib/types";

export function StyleWorkbench({
  projectId,
  initialSources,
  initialAssets,
}: {
  projectId: string;
  initialSources: StyleSource[];
  initialAssets: StyleAsset[];
}) {
  const queryClient = useQueryClient();
  const sources = useQuery({
    queryKey: ["style-sources", projectId],
    queryFn: () => api.listStyleSources(projectId),
    initialData: initialSources,
  });
  const assets = useQuery({
    queryKey: ["style-assets", projectId],
    queryFn: () => api.listStyleAssets(projectId),
    initialData: initialAssets,
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["style-sources", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["style-assets", projectId] });
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">
              ← 返回项目
            </Link>
            <h1 className="mt-1 font-serif text-2xl">文风库</h1>
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[360px_minmax(0,1fr)_420px]">
        <aside>
          <SourcePanel projectId={projectId} sources={sources.data ?? []} onChanged={refresh} />
        </aside>
        <section className="space-y-4">
          <Card>
            <h2 className="mb-3 font-serif text-base">风格资产</h2>
            <ul className="space-y-2 text-sm">
              {(assets.data ?? []).map((asset) => (
                <li key={asset.id} className="rounded border border-line p-3">
                  <div className="flex items-center justify-between">
                    <span>{asset.name}</span>
                    <span className="text-xs text-muted">{asset.kind}</span>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        </section>
        <aside className="space-y-4">
          <Card>
            <p className="text-sm text-muted">资产详情、混合与盲评将在下一个任务接入。</p>
          </Card>
        </aside>
      </div>
    </main>
  );
}
