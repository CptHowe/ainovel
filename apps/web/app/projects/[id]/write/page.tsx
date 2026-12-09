"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { WritingWorkbench } from "@/components/writing/writing-workbench";
import { api } from "@/lib/api";

export default function WritingPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const bible = useQuery({
    queryKey: ["bible", projectId],
    queryFn: () => api.getBible(projectId),
  });
  const chapters = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
  });

  if (bible.isLoading || chapters.isLoading) {
    return <main className="p-10 text-sm text-muted">正在加载写作台…</main>;
  }
  if (bible.isError || chapters.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{(bible.error ?? chapters.error)?.message}
        <Link href={`/projects/${projectId}`} className="ml-3 underline">
          返回圣经
        </Link>
      </main>
    );
  }
  if (!bible.data) {
    return <main className="p-10 text-sm text-muted">项目不存在。</main>;
  }
  return (
    <WritingWorkbench
      projectId={projectId}
      bible={bible.data}
      initialChapters={chapters.data ?? []}
    />
  );
}
