"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAssetDetail } from "@/lib/types";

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
  if (!detail.version) return <Card><p className="text-sm text-muted">资产没有版本。</p></Card>;
  return (
    <Card>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-serif text-base">{detail.name}</h2>
        <Badge tone={detail.status === "active" ? "success" : "neutral"}>{detail.status}</Badge>
      </div>
      <p className="mb-3 text-sm text-muted">{detail.version.profile_json.summary}</p>
      <p className="mb-3 text-xs text-muted">
        当前版本 v{detail.version.version}
        {versions.data ? ` · 历史 ${versions.data.length} 个版本` : ""}
      </p>
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <Label>规则（每行一条）</Label>
          <Textarea aria-label="风格规则" rows={5} value={rules} onChange={(event) => setRules(event.target.value)} />
        </div>
        <div>
          <Label>反模式（每行一条）</Label>
          <Textarea aria-label="反模式" rows={5} value={anti} onChange={(event) => setAnti(event.target.value)} />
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
      <div className="mt-2 flex justify-end">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>保存新版本</Button>
      </div>
      {save.error ? <p className="mt-2 text-xs text-red-700">{save.error.message}</p> : null}
    </Card>
  );
}
