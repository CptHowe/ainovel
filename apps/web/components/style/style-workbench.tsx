"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { Card } from "@/components/ui";
import { LLMConfigDialog } from "@/components/llm-config-dialog";
import { ApplyToChapter } from "@/components/style/apply-to-chapter";
import { AssetDetail } from "@/components/style/asset-detail";
import { BlendBuilder } from "@/components/style/blend-builder";
import { EvaluationLauncher } from "@/components/style/evaluation-launcher";
import { EvaluationPanel } from "@/components/style/evaluation-panel";
import { ImportStyleGuide } from "@/components/style/import-style-guide";
import { MobileNav } from "@/components/mobile-nav";
import { SourcePanel } from "@/components/style/source-panel";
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
  const [selectedAsset, setSelectedAsset] = useState<string | null>(null);
  const [evaluationId, setEvaluationId] = useState<string | null>(null);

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
  const detail = useQuery({
    queryKey: ["style-asset", selectedAsset],
    queryFn: () => api.getStyleAsset(selectedAsset!),
    enabled: Boolean(selectedAsset),
  });
  const evaluation = useQuery({
    queryKey: ["style-evaluation", evaluationId],
    queryFn: () => api.getStyleEvaluation(evaluationId!),
    enabled: Boolean(evaluationId),
    refetchInterval: (query) =>
      query.state.data?.variant_a_text ? false : 1000,
  });
  const evaluations = useQuery({
    queryKey: ["style-evaluations", selectedAsset],
    queryFn: () => api.listStyleEvaluations(selectedAsset!),
    enabled: Boolean(selectedAsset),
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["style-sources", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["style-assets", projectId] });
    if (selectedAsset) {
      void queryClient.invalidateQueries({ queryKey: ["style-asset", selectedAsset] });
      void queryClient.invalidateQueries({
        queryKey: ["style-asset-versions", selectedAsset],
      });
      void queryClient.invalidateQueries({
        queryKey: ["style-evaluations", selectedAsset],
      });
    }
    if (evaluationId) {
      void queryClient.invalidateQueries({ queryKey: ["style-evaluation", evaluationId] });
    }
  }

  return (
    <main className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-paper/85 px-4 py-3 backdrop-blur supports-[backdrop-filter]:bg-paper/70 sm:px-6 sm:py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div className="min-w-0">
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">
              ← 返回项目
            </Link>
            <h1 className="mt-1 truncate font-serif text-2xl">文风库</h1>
          </div>
          <LLMConfigDialog />
        </div>
      </header>
      <div
        className={`mx-auto grid max-w-[1600px] grid-cols-[minmax(0,1fr)] gap-5 p-4 pb-24 md:pb-5 lg:p-6 ${
          detail.data
            ? "xl:grid-cols-[320px_minmax(0,1fr)_360px] 2xl:grid-cols-[340px_minmax(0,1fr)_400px]"
            : "xl:grid-cols-[320px_minmax(0,1fr)]"
        }`}
      >
        <aside>
          <SourcePanel projectId={projectId} sources={sources.data ?? []} onChanged={refresh} />
        </aside>
        <section className="space-y-4">
          {!detail.data && (assets.data ?? []).length > 0 ? (
            <Card>
              <p className="text-sm text-muted">选择一个风格资产，查看详情与评测。</p>
            </Card>
          ) : null}
          <Card>
            <h2 className="mb-3 font-serif text-base">风格资产</h2>
            <ul className="space-y-2 text-sm">
              {(assets.data ?? []).length === 0 ? (
                <li className="rounded-md border border-dashed border-line px-3 py-8 text-center text-sm text-muted">
                  还没有风格资产。先分析左侧语料，或导入 StyleGuide。
                </li>
              ) : null}
              {(assets.data ?? []).map((asset) => (
                <li key={asset.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedAsset(asset.id);
                      setEvaluationId(null);
                    }}
                    className={`flex min-h-11 w-full items-center justify-between rounded border border-line px-3 py-2 text-left sm:min-h-0 ${
                      selectedAsset === asset.id ? "bg-hover" : "hover:bg-hover/60"
                    }`}
                  >
                    <span>{asset.name}</span>
                    <span className="text-xs text-muted">{asset.kind}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          {detail.data ? (
            <AssetDetail key={detail.data.id} detail={detail.data} onChanged={refresh} />
          ) : null}
          <div className={detail.data ? "space-y-4" : "grid gap-4 xl:grid-cols-2"}>
            <BlendBuilder
              projectId={projectId}
              assets={assets.data ?? []}
              onCreated={(asset) => {
                refresh();
                setSelectedAsset(asset.id);
                setEvaluationId(null);
              }}
            />
            <ImportStyleGuide
              projectId={projectId}
              onCreated={(asset) => {
                refresh();
                setSelectedAsset(asset.id);
                setEvaluationId(null);
              }}
            />
          </div>
        </section>
        {detail.data ? (
          <aside className="space-y-4">
            <ApplyToChapter projectId={projectId} assetId={detail.data.id} />
            <EvaluationLauncher
              assetId={detail.data.id}
              history={evaluations.data ?? []}
              onCreated={(id) => {
                setEvaluationId(id);
                refresh();
              }}
              onSelect={setEvaluationId}
            />
            {evaluationId && evaluation.data ? (
              <EvaluationPanel evaluation={evaluation.data} onChanged={refresh} />
            ) : null}
          </aside>
        ) : null}
      </div>
      <MobileNav projectId={projectId} />
    </main>
  );
}
