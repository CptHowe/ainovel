"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";

import { ExtractProjectDialog } from "@/components/extract-project-dialog";
import { LLMConfigDialog } from "@/components/llm-config-dialog";
import { ProjectForm } from "@/components/project-form";
import { Badge, Card } from "@/components/ui";
import { api } from "@/lib/api";
import type { ProjectCreate } from "@/lib/types";

export default function HomePage() {
  const queryClient = useQueryClient();
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.listProjects });
  const createProject = useMutation({
    mutationFn: (input: ProjectCreate) => api.createProject(input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["projects"] }),
  });

  return (
    <main className="mx-auto max-w-6xl px-6 py-12 lg:py-16">
      <header className="mb-10 flex items-end justify-between gap-4 border-b border-line pb-5">
        <div>
          <p className="text-xs uppercase tracking-[0.3em] text-accent">AI Novel</p>
          <h1 className="mt-1 font-serif text-3xl">创作中枢</h1>
          <p className="mt-2 text-sm text-muted">先立设定，再写正文。每一次写入都需要你的确认。</p>
        </div>
        <LLMConfigDialog />
      </header>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-8 md:grid-cols-[360px_minmax(0,1fr)]">
        <Card className="min-w-0 md:sticky md:top-10 md:self-start">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 className="font-serif text-lg">新建项目</h2>
            <ExtractProjectDialog />
          </div>
          <ProjectForm
            onSubmit={async (input) => {
              await createProject.mutateAsync(input);
            }}
            pending={createProject.isPending}
            error={createProject.error instanceof Error ? createProject.error.message : null}
          />
        </Card>

        <section className="min-w-0">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-serif text-lg">我的项目</h2>
            <Badge tone="accent">{projects.data?.length ?? 0} 个</Badge>
          </div>

          {projects.isLoading ? <p className="text-sm text-muted">加载中…</p> : null}
          {projects.isError ? (
            <p className="text-sm text-danger">加载失败：{projects.error.message}</p>
          ) : null}
          {projects.data && projects.data.length === 0 ? (
            <Card className="text-sm text-muted">还没有项目，先在左侧创建一本小说。</Card>
          ) : null}

          <div className="grid grid-cols-[minmax(0,1fr)] gap-3 sm:grid-cols-2">
            {projects.data?.map((project) => (
              <Link key={project.id} href={`/projects/${project.id}`} className="block h-full min-w-0">
                <Card className="h-full transition hover:border-accent">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="truncate font-serif text-lg">{project.title}</h3>
                      <p className="mt-1 line-clamp-2 text-sm text-muted">
                        {project.synopsis || "暂无简介"}
                      </p>
                    </div>
                    <div className="shrink-0">
                      <Badge>{project.genre || "未设题材"}</Badge>
                    </div>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}
