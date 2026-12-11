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
  const [confirmed, setConfirmed] = useState(false);
  const selectedChapter = (chapters.data ?? []).find((item) => item.id === chapterId);
  const currentStyle =
    typeof selectedChapter?.style_guide_json.name === "string"
      ? selectedChapter.style_guide_json.name
      : "";
  const apply = useMutation({
    mutationFn: async () => {
      const guide = await api.exportStyleGuide(assetId);
      await api.updateChapter(chapterId, { style_guide: guide });
      return guide;
    },
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">应用到章节</h2>
      <Label>章节</Label>
      <Select
        value={chapterId}
        onChange={(event) => {
          setChapterId(event.target.value);
          setConfirmed(false);
          apply.reset();
        }}
        aria-label="目标章节"
      >
        <option value="">请选择</option>
        {(chapters.data ?? []).map((chapter) => (
          <option key={chapter.id} value={chapter.id}>
            {chapter.title}
          </option>
        ))}
      </Select>
      {selectedChapter ? (
        <div className="mt-2 rounded border border-line bg-white/60 p-2 text-xs text-muted">
          <p>当前风格：{currentStyle || "无"}</p>
          <p>应用后将覆盖该章节现有的风格快照，已生成的正文不受影响。</p>
          <label className="mt-2 flex items-center gap-2 text-xs text-ink">
            <input
              type="checkbox"
              aria-label="确认覆盖当前章节风格"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
            />
            确认覆盖当前章节风格
          </label>
        </div>
      ) : null}
      <Button
        className="mt-2 w-full"
        onClick={() => apply.mutate()}
        disabled={apply.isPending || !chapterId || !confirmed}
      >
        应用风格
      </Button>
      {apply.error ? <p className="mt-2 text-xs text-red-700">{apply.error.message}</p> : null}
      {apply.isSuccess ? (
        <p className="mt-2 text-xs text-emerald-700">已应用「{apply.data.name}」并保存快照。</p>
      ) : null}
    </Card>
  );
}
