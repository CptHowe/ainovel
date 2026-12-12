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
      {evaluation.revealed ? <MetricsTable metrics={evaluation.metrics_json} /> : null}
      {choose.error ? <p className="mt-2 text-xs text-red-700">{choose.error.message}</p> : null}
    </Card>
  );
}

function MetricsTable({ metrics }: { metrics: Record<string, unknown> }) {
  const rows: Array<[string, string]> = [
    ["a_distance", "A 版距离"],
    ["b_distance", "B 版距离"],
    ["baseline_distance", "基线距离"],
    ["candidate_distance", "风格版距离"],
  ];
  const values = rows
    .map(([key, label]) => [label, metrics[key]] as const)
    .filter(([, value]) => typeof value === "number");
  if (values.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="mb-1 text-xs text-muted">指标（越低越接近目标风格）</p>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <tbody>
            {values.map(([label, value]) => (
              <tr key={label} className="border-t border-line">
                <td className="py-1 text-muted">{label}</td>
                <td className="py-1 text-right">{Number(value).toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
