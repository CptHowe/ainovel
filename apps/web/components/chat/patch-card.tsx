"use client";

import { useEffect, useState } from "react";

import { Badge, Button } from "@/components/ui";
import type { Patch, PatchItem } from "@/lib/types";

const OP_LABELS: Record<string, string> = {
  create: "新增",
  update: "修改",
  delete: "删除",
};

const KIND_LABELS: Record<string, string> = {
  entity: "实体",
  relation: "关系",
  event: "事件",
  outline_node: "大纲",
};

function itemTitle(item: PatchItem): string {
  const payloadName = item.payload_json.name ?? item.payload_json.title;
  const beforeName = item.before_json?.name ?? item.before_json?.title;
  return String(payloadName ?? beforeName ?? item.target_id ?? item.kind);
}

function actionableItems(patch: Patch): PatchItem[] {
  return patch.items.filter(
    (item) => item.status === "pending" || item.status === "failed",
  );
}

export function PatchCard({
  patch,
  onAccept,
  onReject,
  busy = false,
  error = null,
}: {
  patch: Patch;
  onAccept: (itemIds: string[]) => void | Promise<void>;
  onReject: (itemIds: string[]) => void | Promise<void>;
  busy?: boolean;
  error?: string | null;
}) {
  const actionable = actionableItems(patch);
  const [selected, setSelected] = useState<string[]>(actionable.map((item) => item.id));

  useEffect(() => {
    setSelected(actionableItems(patch).map((item) => item.id));
  }, [patch.id]);

  function toggle(itemId: string) {
    setSelected((current) =>
      current.includes(itemId)
        ? current.filter((id) => id !== itemId)
        : [...current, itemId],
    );
  }

  const failed = actionable.filter((item) => item.status === "failed");
  const disabled = busy || actionable.length === 0;

  return (
    <div className="space-y-3" data-testid="patch-card">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{patch.summary}</p>
          <p className="text-xs text-muted">{actionable.length} 条待处理</p>
        </div>
        <Badge tone={patch.status === "pending" ? "accent" : "neutral"}>{patch.status}</Badge>
      </div>

      <div className="space-y-2">
        {patch.items.map((item) => {
          const canSelect = item.status === "pending" || item.status === "failed";
          const title = itemTitle(item);
          return (
            <div key={item.id} className="rounded-md border border-line bg-white/70 p-2">
              <div className="flex items-start gap-2">
                {canSelect ? (
                  <input
                    type="checkbox"
                    aria-label={`选择 ${title}`}
                    checked={selected.includes(item.id)}
                    onChange={() => toggle(item.id)}
                    className="mt-1"
                  />
                ) : (
                  <span className="mt-1 w-3" />
                )}
                <div className="min-w-0 flex-1">
                  <p className="text-sm">
                    <Badge tone={item.op === "delete" ? "danger" : "accent"}>
                      {OP_LABELS[item.op] ?? item.op}
                    </Badge>{" "}
                    <span className="font-medium">{title}</span>{" "}
                    <span className="text-xs text-muted">
                      {KIND_LABELS[item.kind] ?? item.kind}
                    </span>{" "}
                    <Badge tone={item.status === "failed" ? "danger" : "neutral"}>
                      {item.status}
                    </Badge>
                  </p>

                  {item.op === "update" ? (
                    <div className="mt-1 grid gap-1 text-xs">
                      <div>
                        <p className="text-muted">修改前</p>
                        <pre className="overflow-x-auto rounded bg-stone-100 p-1">
                          {JSON.stringify(item.before_json ?? {}, null, 2)}
                        </pre>
                      </div>
                      <div>
                        <p className="text-muted">修改后</p>
                        <pre className="overflow-x-auto rounded bg-amber-50 p-1">
                          {JSON.stringify(item.payload_json, null, 2)}
                        </pre>
                      </div>
                    </div>
                  ) : item.op === "delete" ? (
                    <p className="mt-1 text-xs text-red-700">删除后不可恢复。</p>
                  ) : (
                    <pre className="mt-1 overflow-x-auto rounded bg-stone-100 p-1 text-xs">
                      {JSON.stringify(item.payload_json, null, 2)}
                    </pre>
                  )}

                  {item.error ? (
                    <p className="mt-1 text-xs text-red-700">{item.error}</p>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {error ? <p className="text-sm text-red-700">{error}</p> : null}

      <div className="flex flex-wrap gap-1">
        {failed.length > 0 ? (
          <Button
            variant="outline"
            onClick={() => onAccept(failed.map((item) => item.id))}
            disabled={busy}
          >
            重试失败项（{failed.length}）
          </Button>
        ) : null}
        <Button
          onClick={() => onAccept(selected)}
          disabled={disabled || selected.length === 0}
        >
          采纳所选
        </Button>
        <Button
          variant="outline"
          onClick={() => onReject(selected)}
          disabled={disabled || selected.length === 0}
        >
          拒绝所选
        </Button>
        <Button
          variant="ghost"
          onClick={() => onAccept(actionable.map((item) => item.id))}
          disabled={disabled}
        >
          全部采纳
        </Button>
        <Button
          variant="ghost"
          onClick={() => onReject(actionable.map((item) => item.id))}
          disabled={disabled}
        >
          全部拒绝
        </Button>
      </div>
    </div>
  );
}
