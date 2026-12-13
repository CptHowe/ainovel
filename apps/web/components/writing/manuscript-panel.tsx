"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Select, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { ChapterVersionDetail, ChapterVersionSummary } from "@/lib/types";

export function ManuscriptPanel({
  chapterId,
  versions,
  version,
  onChanged,
}: {
  chapterId: string;
  versions: ChapterVersionSummary[];
  version: ChapterVersionDetail | null;
  onChanged: () => void;
}) {
  const [selectedId, setSelectedId] = useState(version?.id ?? "");
  const needsFetch = Boolean(selectedId) && selectedId !== version?.id;
  const selectedQuery = useQuery({
    queryKey: ["version", selectedId],
    queryFn: () => api.getVersion(selectedId),
    enabled: needsFetch,
  });
  const current = needsFetch ? selectedQuery.data ?? null : version;
  const [content, setContent] = useState(current?.content ?? "");
  useEffect(() => {
    setContent(current?.content ?? "");
  }, [current?.id, current?.content]);
  useEffect(() => {
    if (version) {
      setSelectedId(version.id);
    }
  }, [version]);
  const save = useMutation({
    mutationFn: () => api.updateVersion(current!.id, content),
    onSuccess: onChanged,
  });
  const approve = useMutation({
    mutationFn: () => api.approveVersion(current!.id, true),
    onSuccess: onChanged,
  });

  function handleApprove() {
    if (!current) {
      return;
    }
    const issues =
      (current.review_json as { critic?: { issues?: Array<{ severity: string }> } })
        .critic?.issues ?? [];
    const blockers = issues.filter((issue) => issue.severity === "blocker");
    if (blockers.length > 0 && !window.confirm("存在阻断问题，仍要定稿吗？")) {
      return;
    }
    approve.mutate();
  }

  return (
    <Card>
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="font-serif text-base">正文</h2>
        <div className="flex items-center gap-2">
          <Select
            value={selectedId}
            onChange={(event) => setSelectedId(event.target.value)}
            aria-label="版本"
          >
            {versions.map((item) => (
              <option key={item.id} value={item.id}>
                v{item.version} · {item.status}
              </option>
            ))}
          </Select>
          {current ? <Badge>{current.word_count} 字</Badge> : null}
        </div>
      </div>
      <Textarea
        aria-label="正文"
        rows={18}
        value={content}
        onChange={(event) => setContent(event.target.value)}
        className="min-h-[420px] font-serif text-[17px] leading-8"
      />
      <div className="mt-2 flex justify-end gap-2">
        <Button
          variant="outline"
          onClick={() => save.mutate()}
          disabled={!current || save.isPending || current.status !== "draft"}
        >
          保存草稿
        </Button>
        <Button
          onClick={handleApprove}
          disabled={!current || approve.isPending || current.status !== "draft"}
        >
          定稿
        </Button>
      </div>
      {save.error ? (
        <p className="mt-2 text-xs text-danger">{save.error.message}</p>
      ) : null}
      {approve.error ? (
        <p className="mt-2 text-xs text-danger">{approve.error.message}</p>
      ) : null}
    </Card>
  );
}
