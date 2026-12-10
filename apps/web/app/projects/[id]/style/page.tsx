"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { StyleWorkbench } from "@/components/style/style-workbench";
import { api } from "@/lib/api";

export default function StylePage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const sources = useQuery({
    queryKey: ["style-sources", projectId],
    queryFn: () => api.listStyleSources(projectId),
  });
  const assets = useQuery({
    queryKey: ["style-assets", projectId],
    queryFn: () => api.listStyleAssets(projectId),
  });
  if (sources.isLoading || assets.isLoading) {
    return <main className="p-10 text-sm text-muted">正在加载文风库…</main>;
  }
  if (sources.isError || assets.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{(sources.error ?? assets.error)?.message}
        <Link href={`/projects/${projectId}`} className="ml-3 underline">
          返回项目
        </Link>
      </main>
    );
  }
  return (
    <StyleWorkbench
      projectId={projectId}
      initialSources={sources.data ?? []}
      initialAssets={assets.data ?? []}
    />
  );
}
