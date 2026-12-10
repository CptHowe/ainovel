"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Button, Card, Label, Select } from "@/components/ui";
import { api } from "@/lib/api";

export function ApplyToChapter({
  projectId,
  assetId,
}: {
  projectId: string;
  assetId: string;
}) {
  const chapters = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
  });
  const [chapterId, setChapterId] = useState("");
  const apply = useMutation({
    mutationFn: async () => {
      const guide = await api.exportStyleGuide(assetId);
      return api.updateChapter(chapterId, { style_guide: guide });
    },
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">应用到章节</h2>
      <Label>章节</Label>
      <Select value={chapterId} onChange={(event) => setChapterId(event.target.value)} aria-label="目标章节">
        <option value="">请选择</option>
        {(chapters.data ?? []).map((chapter) => (
          <option key={chapter.id} value={chapter.id}>{chapter.title}</option>
        ))}
      </Select>
      <Button
        className="mt-2 w-full"
        onClick={() => apply.mutate()}
        disabled={apply.isPending || !chapterId}
      >
        应用风格
      </Button>
      {apply.error ? <p className="mt-2 text-xs text-red-700">{apply.error.message}</p> : null}
      {apply.isSuccess ? <p className="mt-2 text-xs text-emerald-700">已应用并保存快照。</p> : null}
    </Card>
  );
}
