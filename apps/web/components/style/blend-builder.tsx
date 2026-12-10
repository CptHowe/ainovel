"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAsset } from "@/lib/types";

export function BlendBuilder({
  projectId,
  assets,
  onCreated,
}: {
  projectId: string;
  assets: StyleAsset[];
  onCreated: () => void;
}) {
  const sources = assets.filter((asset) => asset.kind === "source");
  const [selected, setSelected] = useState<string[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [name, setName] = useState("");
  const blend = useMutation({
    mutationFn: () => {
      const total = selected.reduce((sum, id) => sum + (weights[id] ?? 1), 0);
      return api.blendStyleAssets(projectId, {
        name,
        components: selected.map((id) => ({ asset_id: id, weight: (weights[id] ?? 1) / total })),
      });
    },
    onSuccess: onCreated,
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
        {sources.map((asset) => (
          <label key={asset.id} className="flex items-center gap-2">
            <input
              type="checkbox"
              aria-label={`选择 ${asset.name}`}
              checked={selected.includes(asset.id)}
              onChange={() => toggle(asset.id)}
            />
            <span>{asset.name}</span>
            {selected.includes(asset.id) ? (
              <Input
                type="number"
                min={0.1}
                max={1}
                step={0.1}
                className="w-24"
                value={weights[asset.id] ?? 1}
                onChange={(event) =>
                  setWeights((current) => ({ ...current, [asset.id]: Number(event.target.value) }))
                }
              />
            ) : null}
          </label>
        ))}
        <div>
          <Label>混合名称</Label>
          <Input aria-label="混合名称" value={name} onChange={(event) => setName(event.target.value)} />
        </div>
        <Button
          className="w-full"
          onClick={() => blend.mutate()}
          disabled={blend.isPending || selected.length < 2 || selected.length > 4 || !name}
        >
          创建混合资产
        </Button>
      </div>
      {blend.error ? <p className="mt-2 text-xs text-red-700">{blend.error.message}</p> : null}
    </Card>
  );
}
