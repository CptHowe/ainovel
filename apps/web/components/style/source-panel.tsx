"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Input, Label, Select, Textarea } from "@/components/ui";
import { api, streamStyleJobEvents } from "@/lib/api";
import type { StyleSource } from "@/lib/types";

type SourceMode = "upload" | "public_domain" | "project_chapters" | "builtin";

const BUILTIN_EXAMPLES = [
  {
    id: "demo-cold-prose",
    title: "内置示例：冷峻短句",
    license: "原创示例，CC0，仅用于演示",
  },
  {
    id: "demo-warm-dialogue",
    title: "内置示例：温暖对白",
    license: "原创示例，CC0，仅用于演示",
  },
  {
    id: "demo-dense-action",
    title: "内置示例：密集动作",
    license: "原创示例，CC0，仅用于演示",
  },
];

export function SourcePanel({
  projectId,
  sources,
  onChanged,
}: {
  projectId: string;
  sources: StyleSource[];
  onChanged: () => void;
}) {
  const [mode, setMode] = useState<SourceMode>("upload");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [license, setLicense] = useState("");
  const [rights, setRights] = useState(false);
  const [chapterIds, setChapterIds] = useState<string[]>([]);
  const [exampleId, setExampleId] = useState(BUILTIN_EXAMPLES[0].id);
  const [fileError, setFileError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<{ status: string; progress: number } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  }, [onChanged]);
  const chapters = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
    enabled: mode === "project_chapters",
  });
  const approvedChapters = (chapters.data ?? []).filter(
    (chapter) => chapter.status === "approved" && chapter.approved_version_id,
  );
  const create = useMutation({
    mutationFn: () => {
      if (mode === "builtin") {
        return api.createStyleSource(projectId, {
          source_type: "builtin",
          example_id: exampleId,
          rights_confirmed: rights,
        });
      }
      if (mode === "project_chapters") {
        return api.createStyleSource(projectId, {
          title,
          source_type: "project_chapters",
          chapter_ids: chapterIds,
          license_note: license,
          rights_confirmed: rights,
        });
      }
      return api.createStyleSource(projectId, {
        title,
        source_type: mode,
        content,
        license_note: license,
        rights_confirmed: rights,
      });
    },
    onSuccess: () => {
      setTitle("");
      setContent("");
      setLicense("");
      setRights(false);
      setChapterIds([]);
      setFileError(null);
      if (fileRef.current) fileRef.current.value = "";
      onChanged();
    },
  });
  const analyze = useMutation({
    mutationFn: (sourceId: string) => api.analyzeStyleSource(sourceId),
    onSuccess: (created) => {
      setJob({ status: created.status, progress: created.progress });
      setJobId(created.id);
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: (sourceId: string) => api.deleteStyleSource(sourceId),
    onSuccess: onChanged,
  });
  useEffect(() => {
    if (!jobId) return;
    const controller = new AbortController();
    void streamStyleJobEvents(
      jobId,
      (event) => {
        if (event.event === "snapshot") {
          const snapshot = event.data.job as
            | { status?: string; progress?: number }
            | undefined;
          if (snapshot) {
            setJob({
              status: String(snapshot.status ?? ""),
              progress: Number(snapshot.progress ?? 0),
            });
          }
        }
        if (event.event === "job_status") {
          setJob({
            status: String(event.data.status ?? ""),
            progress: Number(event.data.progress ?? 0),
          });
        }
        if (event.event === "done") {
          onChangedRef.current();
          setJobId(null);
        }
      },
      controller.signal,
    ).catch(() => {
      void api
        .getStyleJob(jobId)
        .then((detail) => setJob({ status: detail.status, progress: detail.progress }))
        .catch(() => undefined);
    });
    return () => controller.abort();
  }, [jobId]);

  async function readFile(file: File | undefined) {
    if (!file) return;
    try {
      const text = await file.text();
      setContent(text);
      if (!title) setTitle(file.name.replace(/\.[^.]+$/, ""));
      setFileError(null);
    } catch {
      setFileError("文件读取失败");
    }
  }

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">语料库</h2>
      <div className="space-y-2">
        <div>
          <Label>来源类型</Label>
          <Select
            aria-label="来源类型"
            value={mode}
            onChange={(event) => {
              setMode(event.target.value as SourceMode);
              create.reset();
            }}
          >
            <option value="upload">上传文本</option>
            <option value="public_domain">公版文本</option>
            <option value="project_chapters">项目定稿章节</option>
            <option value="builtin">内置示例</option>
          </Select>
        </div>
        {mode === "builtin" ? (
          <div className="rounded border border-line bg-white/60 p-2 text-xs">
            {BUILTIN_EXAMPLES.map((example) => (
              <label key={example.id} className="flex items-start gap-2">
                <input
                  type="radio"
                  aria-label={example.title}
                  checked={exampleId === example.id}
                  onChange={() => setExampleId(example.id)}
                />
                <span>
                  <span className="block text-sm text-ink">{example.title}</span>
                  <span className="text-muted">{example.license}</span>
                </span>
              </label>
            ))}
          </div>
        ) : (
          <div>
            <Label>来源标题</Label>
            <Input
              aria-label="来源标题"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </div>
        )}
        {mode === "project_chapters" ? (
          <div className="rounded border border-line bg-white/60 p-2 text-xs">
            <Label>已定稿章节</Label>
            {chapters.isLoading ? (
              <p className="text-muted">正在加载章节…</p>
            ) : approvedChapters.length === 0 ? (
              <p className="text-muted">暂无已定稿章节，请先在写作页定稿。</p>
            ) : (
              approvedChapters.map((chapter) => (
                <label key={chapter.id} className="flex items-center gap-2 py-0.5">
                  <input
                    type="checkbox"
                    aria-label={`选择章节 ${chapter.title}`}
                    checked={chapterIds.includes(chapter.id)}
                    onChange={(event) =>
                      setChapterIds((current) =>
                        event.target.checked
                          ? [...current, chapter.id]
                          : current.filter((id) => id !== chapter.id),
                      )
                    }
                  />
                  <span>{chapter.title}</span>
                </label>
              ))
            )}
          </div>
        ) : null}
        {mode === "upload" || mode === "public_domain" ? (
          <>
            <div>
              <Label>语料文本</Label>
              <Textarea
                aria-label="语料文本"
                rows={5}
                value={content}
                onChange={(event) => setContent(event.target.value)}
              />
            </div>
            <div>
              <Label>从文件导入（.txt / .md）</Label>
              <input
                ref={fileRef}
                type="file"
                accept=".txt,.md,text/plain,text/markdown"
                className="block w-full text-xs text-muted"
                onChange={(event) => void readFile(event.target.files?.[0])}
              />
            </div>
            <p className="text-xs text-muted">
              当前 {content.replace(/\s+/g, "").length} 字，至少需要 5000 字。
            </p>
          </>
        ) : null}
        {mode === "builtin" || mode === "project_chapters" ? null : (
          <div>
            <Label>授权说明</Label>
            <Input
              aria-label="授权说明"
              value={license}
              onChange={(event) => setLicense(event.target.value)}
            />
          </div>
        )}
        <label className="flex items-center gap-2 text-xs text-muted">
          <input
            type="checkbox"
            checked={rights}
            onChange={(event) => setRights(event.target.checked)}
          />
          我确认拥有该语料的使用权
        </label>
        <Button
          className="w-full"
          onClick={() => create.mutate()}
          disabled={create.isPending || !rights}
        >
          导入语料
        </Button>
        {fileError ? <p className="text-xs text-red-700">{fileError}</p> : null}
        {job ? (
          <p className="text-xs text-muted">
            分析任务：{job.status} · {job.progress}%
          </p>
        ) : null}
      </div>
      <ul className="mt-3 space-y-2 text-xs">
        {sources.map((source) => (
          <li key={source.id} className="rounded border border-line p-2">
            <div className="flex items-center justify-between">
              <span className="truncate">{source.title}</span>
              <Badge tone={source.status === "ready" ? "success" : "neutral"}>
                {source.status}
              </Badge>
            </div>
            <p className="mt-1 text-muted">
              {source.char_count} 字 · {source.source_type}
            </p>
            {source.error ? <p className="mt-1 text-red-700">{source.error}</p> : null}
            <div className="mt-1 flex gap-2">
              <Button
                variant="ghost"
                onClick={() => analyze.mutate(source.id)}
                disabled={analyze.isPending}
              >
                {source.status === "ready" ? "重析" : "分析"}
              </Button>
              <Button
                variant="ghost"
                onClick={() => remove.mutate(source.id)}
                disabled={remove.isPending}
              >
                删除
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {create.error ? (
        <p className="mt-2 text-xs text-red-700">{create.error.message}</p>
      ) : null}
      {remove.error ? (
        <p className="mt-2 text-xs text-red-700">{remove.error.message}</p>
      ) : null}
    </Card>
  );
}
