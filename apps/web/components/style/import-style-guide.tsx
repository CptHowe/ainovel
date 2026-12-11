"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAsset } from "@/lib/types";

export function ImportStyleGuide({
  projectId,
  onCreated,
}: {
  projectId: string;
  onCreated: (asset: StyleAsset) => void;
}) {
  const [name, setName] = useState("");
  const [raw, setRaw] = useState("");
  const [parseError, setParseError] = useState<string | null>(null);
  const importGuide = useMutation({
    mutationFn: () => {
      let guide: Record<string, unknown>;
      try {
        const parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          throw new Error("JSON 必须是对象");
        }
        guide = parsed as Record<string, unknown>;
      } catch {
        throw new Error("StyleGuide JSON 格式错误");
      }
      return api.importStyleGuide(projectId, {
        name,
        style_guide: { ...guide, name },
      });
    },
    onSuccess: (asset) => {
      onCreated(asset);
      setName("");
      setRaw("");
      setParseError(null);
    },
    onError: (error) => setParseError(error.message),
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">导入外部风格</h2>
      <div className="space-y-2">
        <div>
          <Label>名称</Label>
          <Input
            aria-label="导入风格名称"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div>
          <Label>StyleGuide JSON</Label>
          <Textarea
            aria-label="StyleGuide JSON"
            rows={8}
            placeholder='{"summary": "冷峻", "narrative_rules": ["动作先行"]}'
            value={raw}
            onChange={(event) => setRaw(event.target.value)}
          />
        </div>
        <Button
          className="w-full"
          onClick={() => {
            setParseError(null);
            importGuide.mutate();
          }}
          disabled={importGuide.isPending || !name || !raw.trim()}
        >
          导入风格
        </Button>
        {parseError || importGuide.error ? (
          <p className="text-xs text-red-700">{parseError ?? importGuide.error?.message}</p>
        ) : null}
      </div>
    </Card>
  );
}
