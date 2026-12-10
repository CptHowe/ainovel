"use client";

import { useMutation } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleEvaluation } from "@/lib/types";

export function EvaluationPanel({
  evaluation,
  onChanged,
}: {
  evaluation: StyleEvaluation;
  onChanged: () => void;
}) {
  const choose = useMutation({
    mutationFn: (preference: "a" | "b" | "tie") =>
      api.chooseStyleEvaluation(evaluation.id, preference),
    onSuccess: onChanged,
  });

  if (!evaluation.variant_a_text) {
    return (
      <Card>
        <h2 className="mb-3 font-serif text-base">盲评</h2>
        <p className="text-sm text-muted">正在生成两版文本…</p>
      </Card>
    );
  }

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">盲评</h2>
      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded border border-line p-4 font-serif leading-7">{evaluation.variant_a_text}</div>
        <div className="rounded border border-line p-4 font-serif leading-7">{evaluation.variant_b_text}</div>
      </div>
      {evaluation.revealed && evaluation.mapping ? (
        <p className="mt-2 text-xs text-muted">
          A：{evaluation.mapping.a}；B：{evaluation.mapping.b}
        </p>
      ) : (
        <div className="mt-2 flex gap-2">
          <Button onClick={() => choose.mutate("a")} disabled={choose.isPending}>A 更像</Button>
          <Button onClick={() => choose.mutate("b")} disabled={choose.isPending}>B 更像</Button>
          <Button variant="outline" onClick={() => choose.mutate("tie")} disabled={choose.isPending}>持平</Button>
        </div>
      )}
      {choose.error ? <p className="mt-2 text-xs text-red-700">{choose.error.message}</p> : null}
    </Card>
  );
}
