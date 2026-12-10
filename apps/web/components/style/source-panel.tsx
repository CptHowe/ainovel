"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleSource } from "@/lib/types";

export function SourcePanel({
  projectId,
  sources,
  onChanged,
}: {
  projectId: string;
  sources: StyleSource[];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [license, setLicense] = useState("");
  const [rights, setRights] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  }, [onChanged]);
  const create = useMutation({
    mutationFn: () =>
      api.createStyleSource(projectId, {
        title,
        source_type: "upload",
        content,
        license_note: license,
        rights_confirmed: rights,
      }),
    onSuccess: () => {
      setTitle("");
      setContent("");
      setLicense("");
      setRights(false);
      onChanged();
    },
  });
  const analyze = useMutation({
    mutationFn: (sourceId: string) => api.analyzeStyleSource(sourceId),
    onSuccess: (job) => {
      setJobId(job.id);
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: (sourceId: string) => api.deleteStyleSource(sourceId),
    onSuccess: onChanged,
  });
  const job = useQuery({
    queryKey: ["style-job", jobId],
    queryFn: () => api.getStyleJob(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 800 : false;
    },
  });
  useEffect(() => {
    if (job.data?.status === "succeeded" || job.data?.status === "failed") {
      onChangedRef.current();
      setJobId(null);
    }
  }, [job.data?.status]);

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">语料库</h2>
      <div className="space-y-2">
        <div>
          <Label>来源标题</Label>
          <Input aria-label="来源标题" value={title} onChange={(event) => setTitle(event.target.value)} />
        </div>
        <div>
          <Label>语料文本</Label>
          <Textarea aria-label="语料文本" rows={5} value={content} onChange={(event) => setContent(event.target.value)} />
        </div>
        <div>
          <Label>授权说明</Label>
          <Input aria-label="授权说明" value={license} onChange={(event) => setLicense(event.target.value)} />
        </div>
        <label className="flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" checked={rights} onChange={(event) => setRights(event.target.checked)} />
          我确认拥有该语料的使用权
        </label>
        <Button className="w-full" onClick={() => create.mutate()} disabled={create.isPending || !rights}>
          导入语料
        </Button>
        {job.data ? (
          <p className="text-xs text-muted">
            分析任务：{job.data.status} · {job.data.progress}%
          </p>
        ) : null}
      </div>
      <ul className="mt-3 space-y-2 text-xs">
        {sources.map((source) => (
          <li key={source.id} className="rounded border border-line p-2">
            <div className="flex items-center justify-between">
              <span className="truncate">{source.title}</span>
              <Badge tone={source.status === "ready" ? "success" : "neutral"}>{source.status}</Badge>
            </div>
            <p className="mt-1 text-muted">{source.char_count} 字</p>
            <div className="mt-1 flex gap-2">
              <Button variant="ghost" onClick={() => analyze.mutate(source.id)} disabled={analyze.isPending}>
                分析
              </Button>
              <Button variant="ghost" onClick={() => remove.mutate(source.id)} disabled={remove.isPending}>
                删除
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {create.error ? <p className="mt-2 text-xs text-red-700">{create.error.message}</p> : null}
    </Card>
  );
}
