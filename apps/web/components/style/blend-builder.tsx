"use client";

import { useMemo, useState } from "react";
import { useMutation, useQueries } from "@tanstack/react-query";

import { Button, Card, Input, Label } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAsset, StyleAssetDetail } from "@/lib/types";

function clampWeight(value: number): number {
  if (!Number.isFinite(value)) return 1;
  return Math.min(1, Math.max(0.1, value));
}

export function BlendBuilder({
  projectId,
  assets,
  onCreated,
}: {
  projectId: string;
  assets: StyleAsset[];
  onCreated: (asset: StyleAsset) => void;
}) {
  const sources = assets.filter((asset) => asset.kind === "source");
  const [selected, setSelected] = useState<string[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [name, setName] = useState("");
  const details = useQueries({
    queries: selected.map((id) => ({
      queryKey: ["style-asset", id],
      queryFn: () => api.getStyleAsset(id),
    })),
  });
  const total = selected.reduce((sum, id) => sum + (weights[id] ?? 1), 0);
  const preview = useMemo(() => {
    const loaded = details
      .map((item) => item.data)
      .filter((item): item is StyleAssetDetail => Boolean(item));
    if (selected.length < 2 || loaded.length !== selected.length || total <= 0) {
      return null;
    }
    const normalized = selected.map((id) => ({
      detail: loaded.find((item) => item?.id === id)!,
      weight: (weights[id] ?? 1) / total,
    }));
    const ruleSet = new Set<string>();
    let snippetCount = 0;
    let sentenceMean = 0;
    let dialogueRatio = 0;
    let paragraphMean = 0;
    for (const item of normalized) {
      const version = item.detail.version;
      if (!version) continue;
      for (const rule of version.profile_json.rules_do) ruleSet.add(rule);
      snippetCount += version.snippets_json.length;
      sentenceMean += version.stats_json.sentence_mean * item.weight;
      dialogueRatio += version.stats_json.dialogue_ratio * item.weight;
      paragraphMean += version.stats_json.paragraph_mean * item.weight;
    }
    return {
      sentenceMean: Math.round(sentenceMean * 10) / 10,
      dialogueRatio: Math.round(dialogueRatio * 100),
      paragraphMean: Math.round(paragraphMean * 10) / 10,
      ruleCount: ruleSet.size,
      snippetCount,
    };
  }, [details, selected, total, weights]);
  const blend = useMutation({
    mutationFn: () =>
      api.blendStyleAssets(projectId, {
        name,
        components: selected.map((id) => ({
          asset_id: id,
          weight: (weights[id] ?? 1) / total,
        })),
      }),
    onSuccess: (asset) => {
      onCreated(asset);
      setSelected([]);
      setWeights({});
      setName("");
    },
  });

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">混合器</h2>
      <div className="space-y-2 text-sm">
        {sources.map((asset) => {
          const active = selected.includes(asset.id);
          const weight = weights[asset.id] ?? 1;
          return (
            <div key={asset.id} className="rounded border border-line p-2">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  aria-label={`选择 ${asset.name}`}
                  checked={active}
                  onChange={() => toggle(asset.id)}
                />
                <span>{asset.name}</span>
                {active ? (
                  <span className="ml-auto text-xs text-muted">
                    {Math.round((weight / total) * 100)}%
                  </span>
                ) : null}
              </label>
              {active ? (
                <div className="mt-2 flex items-center gap-2">
                  <Label className="mb-0">权重</Label>
                  <Input
                    type="number"
                    aria-label={`权重 ${asset.name}`}
                    min={0.1}
                    max={1}
                    step={0.1}
                    className="w-24"
                    value={weight}
                    onChange={(event) =>
                      setWeights((current) => ({
                        ...current,
                        [asset.id]: clampWeight(Number(event.target.value)),
                      }))
                    }
                  />
                </div>
              ) : null}
            </div>
          );
        })}
        {preview ? (
          <div className="rounded border border-line bg-surface/60 p-2 text-xs text-muted">
            <p>
              预览：平均句长 {preview.sentenceMean} · 对白占比 {preview.dialogueRatio}% ·
              平均段长 {preview.paragraphMean}
            </p>
            <p className="mt-1">
              规则 {preview.ruleCount} 条 · 代表片段 {preview.snippetCount} 段
            </p>
          </div>
        ) : null}
        <div>
          <Label>混合名称</Label>
          <Input
            aria-label="混合名称"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <Button
          className="w-full"
          onClick={() => blend.mutate()}
          disabled={
            blend.isPending ||
            selected.length < 2 ||
            selected.length > 4 ||
            !name ||
            total <= 0
          }
        >
          创建混合资产
        </Button>
      </div>
      {blend.error ? <p className="mt-2 text-xs text-danger">{blend.error.message}</p> : null}
    </Card>
  );
}
