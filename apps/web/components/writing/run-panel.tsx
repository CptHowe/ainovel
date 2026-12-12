"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Badge, Button, Card, Input, Label, Select, Textarea } from "@/components/ui";
import { api, streamRunEvents } from "@/lib/api";
import type { Chapter, GenerationRun, GenerationStep } from "@/lib/types";

const STAGE_LABELS: Record<string, string> = {
  context: "装配上下文",
  plan: "生成细纲",
  draft: "写正文",
  audit: "审稿体检",
  revise: "修订",
  curate: "提取补丁",
  persist: "保存版本",
};

export function RunPanel({
  chapter,
  activeRunId,
  onFinished,
}: {
  chapter: Chapter;
  activeRunId: string | null;
  onFinished: () => void;
}) {
  const chapterId = chapter.id;
  const [runId, setRunId] = useState<string | null>(activeRunId);
  const [run, setRun] = useState<GenerationRun | null>(null);
  const [steps, setSteps] = useState<GenerationStep[]>([]);
  const [artifact, setArtifact] = useState<{ version: number; wordCount: number } | null>(null);
  const [patchInfo, setPatchInfo] = useState<{ summary: string; itemCount: number } | null>(null);
  const [instructions, setInstructions] = useState("");
  const [targetWords, setTargetWords] = useState(chapter.target_words ?? 3000);
  const [maxRounds, setMaxRounds] = useState(2);
  const [extraRules, setExtraRules] = useState(
    ((chapter.style_guide_json.extra_rules as string[] | undefined) ?? []).join("\n"),
  );
  const finishedRef = useRef(onFinished);
  useEffect(() => {
    finishedRef.current = onFinished;
  }, [onFinished]);
  const create = useMutation({
    mutationFn: async () => {
      const rules = extraRules
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      if (rules.length > 0) {
        await api.updateChapter(chapterId, {
          style_guide: { ...chapter.style_guide_json, extra_rules: rules },
        });
      }
      return api.createRun(chapterId, {
        instructions,
        target_words: targetWords,
        max_revision_rounds: maxRounds,
      });
    },
    onSuccess: (created) => {
      setRun(created);
      setRunId(created.id);
      setArtifact(null);
      setPatchInfo(null);
    },
  });
  const cancel = useMutation({
    mutationFn: () => api.cancelRun(runId!),
    onSuccess: setRun,
  });
  const retry = useMutation({
    mutationFn: () => api.retryRun(runId!),
    onSuccess: (created) => {
      setRun(created);
      setRunId(created.id);
      setArtifact(null);
      setPatchInfo(null);
    },
  });

  useEffect(() => {
    if (!runId) {
      return;
    }
    const controller = new AbortController();
    void streamRunEvents(
      runId,
      (event) => {
        if (event.event === "snapshot") {
          setRun(event.data.run as GenerationRun);
          setSteps((event.data.steps as GenerationStep[]) ?? []);
        }
        if (event.event === "run_status") {
          setRun((current) =>
            current
              ? {
                  ...current,
                  status: String(event.data.status) as GenerationRun["status"],
                  stage: String(event.data.stage ?? current.stage),
                  progress: Number(event.data.progress ?? current.progress),
                }
              : current,
          );
        }
        if (event.event === "stage_started" || event.event === "stage_completed") {
          const seq = Number(event.data.seq);
          setSteps((current) => {
            const next = current.filter((step) => step.seq !== seq);
            next.push({
              seq,
              stage: String(event.data.stage),
              agent: String(event.data.agent ?? ""),
              status: event.event === "stage_completed" ? "succeeded" : "running",
              summary: String(event.data.summary ?? ""),
              error: null,
            });
            return next.sort((a, b) => a.seq - b.seq);
          });
        }
        if (event.event === "artifact_ready") {
          setArtifact({
            version: Number(event.data.version ?? 0),
            wordCount: Number(event.data.word_count ?? 0),
          });
        }
        if (event.event === "patch_created") {
          setPatchInfo({
            summary: String(event.data.summary ?? "写作补丁"),
            itemCount: Number(event.data.item_count ?? 0),
          });
        }
        if (event.event === "done") {
          setRun((current) =>
            current
              ? {
                  ...current,
                  status: String(event.data.status) as GenerationRun["status"],
                }
              : current,
          );
          finishedRef.current();
        }
      },
      controller.signal,
    ).catch(() => undefined);
    return () => controller.abort();
  }, [runId]);

  const active = run ? ["queued", "running"].includes(run.status) : false;
  const styleSource =
    typeof chapter.style_guide_json.source === "string" ? chapter.style_guide_json.source : "";

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">生成</h2>
      {typeof chapter.style_guide_json.name === "string" &&
      chapter.style_guide_json.name ? (
        <p className="mb-2 text-xs text-muted">
          当前风格：{chapter.style_guide_json.name}
          {styleSource ? ` · 来源：${styleSource}` : ""} ·{" "}
          <Link href={`/projects/${chapter.project_id}/style`} className="underline">
            去文风库
          </Link>
        </p>
      ) : null}
      {artifact ? (
        <p className="mb-2 text-xs text-emerald-700">
          新版本 v{artifact.version} 已生成 · {artifact.wordCount} 字
        </p>
      ) : null}
      {patchInfo ? (
        <p className="mb-2 text-xs text-muted">
          生成补丁「{patchInfo.summary}」· {patchInfo.itemCount} 条
        </p>
      ) : null}
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>目标字数</Label>
            <Input
              type="number"
              min={800}
              max={12000}
              value={targetWords}
              onChange={(event) => setTargetWords(Number(event.target.value))}
            />
          </div>
          <div>
            <Label>修订轮数</Label>
            <Select
              value={maxRounds}
              onChange={(event) => setMaxRounds(Number(event.target.value))}
            >
              <option value={0}>0 轮</option>
              <option value={1}>1 轮</option>
              <option value={2}>2 轮</option>
            </Select>
          </div>
        </div>
        <div>
          <Label>重跑指示</Label>
          <Textarea
            aria-label="重跑指示"
            rows={3}
            value={instructions}
            onChange={(event) => setInstructions(event.target.value)}
          />
        </div>
        <div>
          <Label>风格约束（每行一条）</Label>
          <Textarea
            aria-label="风格约束"
            rows={2}
            value={extraRules}
            onChange={(event) => setExtraRules(event.target.value)}
          />
        </div>
        <Button
          className="w-full"
          onClick={() => create.mutate()}
          disabled={create.isPending || active}
        >
          生成本章
        </Button>
      </div>
      {run ? (
        <div className="mt-4 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <Badge
              tone={
                run.status === "succeeded"
                  ? "success"
                  : run.status === "failed"
                    ? "danger"
                    : "neutral"
              }
            >
              {run.status}
            </Badge>
            <span className="tabular-nums text-muted">{run.progress}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-stone-200">
            <div
              className="h-full bg-accent transition-all"
              style={{ width: `${run.progress}%` }}
            />
          </div>
          <ul className="space-y-1 text-xs">
            {steps.map((step) => (
              <li key={step.seq} className="flex items-center justify-between">
                <span>{STAGE_LABELS[step.stage] ?? step.stage}</span>
                <span className={step.status === "failed" ? "text-red-700" : "text-muted"}>
                  {step.status}
                </span>
              </li>
            ))}
          </ul>
          {active ? (
            <Button
              variant="outline"
              className="w-full"
              onClick={() => cancel.mutate()}
              disabled={cancel.isPending}
            >
              取消
            </Button>
          ) : (
            <Button
              variant="outline"
              className="w-full"
              onClick={() => retry.mutate()}
              disabled={retry.isPending}
            >
              重试
            </Button>
          )}
          {run.error_message ? (
            <p className="text-xs text-red-700">{run.error_message}</p>
          ) : null}
        </div>
      ) : null}
      {create.error ? (
        <p className="mt-2 text-xs text-red-700">{create.error.message}</p>
      ) : null}
      {cancel.error ? (
        <p className="mt-2 text-xs text-red-700">{cancel.error.message}</p>
      ) : null}
    </Card>
  );
}
