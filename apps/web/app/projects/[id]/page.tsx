"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Workbench } from "@/components/workbench";
import { api } from "@/lib/api";

export default function ProjectPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const bible = useQuery({
    queryKey: ["bible", projectId],
    queryFn: () => api.getBible(projectId),
  });

  if (bible.isLoading) {
    return <main className="p-10 text-sm text-muted">正在加载项目…</main>;
  }
  if (bible.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{bible.error.message}
        <Link href="/" className="ml-3 underline">
          返回首页
        </Link>
      </main>
    );
  }
  if (!bible.data) {
    return <main className="p-10 text-sm text-muted">项目不存在。</main>;
  }
  return <Workbench projectId={projectId} bible={bible.data} />;
}
