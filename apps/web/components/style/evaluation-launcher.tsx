"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleEvaluation } from "@/lib/types";

export function EvaluationLauncher({
  assetId,
  history,
  onCreated,
  onSelect,
}: {
  assetId: string;
  history: StyleEvaluation[];
  onCreated: (evaluationId: string) => void;
  onSelect: (evaluationId: string) => void;
}) {
  const [prompt, setPrompt] = useState("写一段雨夜客栈的相遇，800 字。");
  const [targetWords, setTargetWords] = useState(800);
  const create = useMutation({
    mutationFn: () => api.evaluateStyleAsset(assetId, prompt, targetWords),
    onSuccess: (evaluation) => onCreated(evaluation.id),
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">盲评</h2>
      <div className="space-y-2">
        <div>
          <Label>评测提示词</Label>
          <Textarea
            aria-label="评测提示词"
            rows={3}
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
          />
        </div>
        <div>
          <Label>目标字数</Label>
          <Input
            type="number"
            aria-label="评测目标字数"
            min={300}
            max={3000}
            value={targetWords}
            onChange={(event) => setTargetWords(Number(event.target.value))}
          />
        </div>
        <Button
          className="w-full"
          onClick={() => create.mutate()}
          disabled={create.isPending || prompt.trim().length < 10}
        >
          开始盲评
        </Button>
        {create.error ? <p className="text-xs text-red-700">{create.error.message}</p> : null}
      </div>
      {history.length > 0 ? (
        <div className="mt-3">
          <Label>历史盲评</Label>
          <ul className="space-y-1 text-xs">
            {history.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className="w-full rounded border border-line px-2 py-1 text-left hover:border-ink"
                  onClick={() => onSelect(item.id)}
                >
                  <span className="block truncate">{item.prompt}</span>
                  <span className="text-muted">
                    {item.created_at.slice(0, 10)} ·{" "}
                    {item.revealed && item.mapping
                      ? `A：${item.mapping.a}；B：${item.mapping.b}`
                      : "未揭示"}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </Card>
  );
}
