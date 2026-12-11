"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAssetDetail } from "@/lib/types";

function confidenceTone(confidence: string): "success" | "accent" | "neutral" {
  if (confidence === "high") return "success";
  if (confidence === "medium") return "accent";
  return "neutral";
}

export function AssetDetail({
  detail,
  onChanged,
}: {
  detail: StyleAssetDetail;
  onChanged: () => void;
}) {
  const [rules, setRules] = useState((detail.version?.profile_json.rules_do ?? []).join("\n"));
  const [anti, setAnti] = useState((detail.version?.profile_json.rules_dont ?? []).join("\n"));
  const [enabledSnippets, setEnabledSnippets] = useState<number[]>(
    (detail.version?.snippets_json ?? []).map((_, index) => index),
  );
  const versions = useQuery({
    queryKey: ["style-asset-versions", detail.id],
    queryFn: () => api.listStyleAssetVersions(detail.id),
  });
  const save = useMutation({
    mutationFn: () =>
      api.updateStyleAsset(detail.id, {
        base_version: detail.version?.version ?? 1,
        narrative_rules: rules.split("\n").filter(Boolean),
        anti_patterns: anti.split("\n").filter(Boolean),
        snippet_indexes: enabledSnippets,
      }),
    onSuccess: onChanged,
  });
  const archive = useMutation({
    mutationFn: () =>
      api.updateStyleAsset(detail.id, {
        base_version: detail.version?.version ?? 1,
        status: detail.status === "active" ? "archived" : "active",
      }),
    onSuccess: onChanged,
  });
  if (!detail.version) {
    return (
      <Card>
        <p className="text-sm text-muted">资产没有版本。</p>
      </Card>
    );
  }
  const stats = detail.version.stats_json;
  const sourceLabel = detail.source_id
    ? "来源语料"
    : detail.kind === "blend"
      ? "混合资产"
      : detail.kind === "imported"
        ? "外部导入"
        : "—";
  return (
    <Card>
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h2 className="font-serif text-base">{detail.name}</h2>
          <p className="mt-1 text-xs text-muted">
            {detail.kind} · {sourceLabel} · 当前版本 v{detail.version.version}
          </p>
        </div>
        <div className="flex gap-1">
          <Badge tone={confidenceTone(detail.version.confidence)}>
            {detail.version.confidence}
          </Badge>
          <Badge tone={detail.status === "active" ? "success" : "neutral"}>
            {detail.status}
          </Badge>
        </div>
      </div>
      <p className="mb-3 text-sm text-muted">{detail.version.profile_json.summary}</p>

      <div className="mb-3 grid grid-cols-2 gap-2 text-xs text-muted md:grid-cols-4">
        <div className="rounded border border-line p-2">
          <p>平均句长</p>
          <p className="mt-1 text-sm text-ink">{stats.sentence_mean}</p>
        </div>
        <div className="rounded border border-line p-2">
          <p>句长波动</p>
          <p className="mt-1 text-sm text-ink">{stats.sentence_stdev}</p>
        </div>
        <div className="rounded border border-line p-2">
          <p>对白占比</p>
          <p className="mt-1 text-sm text-ink">{Math.round(stats.dialogue_ratio * 100)}%</p>
        </div>
        <div className="rounded border border-line p-2">
          <p>平均段长</p>
          <p className="mt-1 text-sm text-ink">{stats.paragraph_mean}</p>
        </div>
      </div>
      {stats.top_4grams.length > 0 ? (
        <p className="mb-3 text-xs text-muted">
          高频四字串：{stats.top_4grams.slice(0, 6).map(([gram]) => gram).join("、")}
        </p>
      ) : null}

      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <Label>规则（每行一条）</Label>
          <Textarea
            aria-label="风格规则"
            rows={5}
            value={rules}
            onChange={(event) => setRules(event.target.value)}
          />
        </div>
        <div>
          <Label>反模式（每行一条）</Label>
          <Textarea
            aria-label="反模式"
            rows={5}
            value={anti}
            onChange={(event) => setAnti(event.target.value)}
          />
        </div>
      </div>
      <div className="mt-3 space-y-2">
        <Label>代表片段</Label>
        {(detail.version.snippets_json ?? []).map((snippet, index) => (
          <label key={index} className="flex items-start gap-2 rounded border border-line p-2 text-xs">
            <input
              type="checkbox"
              aria-label={`启用片段 ${index + 1}`}
              checked={enabledSnippets.includes(index)}
              onChange={(event) =>
                setEnabledSnippets((current) =>
                  event.target.checked
                    ? [...current, index].sort((a, b) => a - b)
                    : current.filter((item) => item !== index),
                )
              }
            />
            <span className="font-serif leading-6">{snippet.text}</span>
          </label>
        ))}
      </div>

      <div className="mt-3">
        <Label>版本记录</Label>
        <ul className="space-y-1 text-xs text-muted">
          {(versions.data ?? []).map((version) => (
            <li key={version.id} className="flex items-center justify-between gap-2">
              <span>
                v{version.version} · {version.note || "无备注"}
                {version.id === detail.current_version_id ? " · 当前" : ""}
              </span>
              <span>
                {version.confidence} · {version.created_at.slice(0, 10)}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-3 flex flex-wrap justify-end gap-2">
        <Button
          variant="outline"
          onClick={() => archive.mutate()}
          disabled={archive.isPending}
        >
          {detail.status === "active" ? "归档资产" : "恢复资产"}
        </Button>
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          保存新版本
        </Button>
      </div>
      {save.error ? (
        <p className="mt-2 text-xs text-red-700">
          {save.error.message}
          <button type="button" className="ml-2 underline" onClick={onChanged}>
            刷新
          </button>
        </p>
      ) : null}
      {archive.error ? (
        <p className="mt-2 text-xs text-red-700">{archive.error.message}</p>
      ) : null}
    </Card>
  );
}
