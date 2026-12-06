"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";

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
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8 flex items-end justify-between border-b border-line pb-4">
        <div>
          <p className="text-xs uppercase tracking-[0.3em] text-accent">AI Novel</p>
          <h1 className="mt-1 font-serif text-3xl">创作中枢</h1>
          <p className="mt-2 text-sm text-muted">先立设定，再写正文。每一次写入都需要你的确认。</p>
        </div>
      </header>

      <div className="grid gap-6 md:grid-cols-[340px_minmax(0,1fr)]">
        <Card>
          <h2 className="mb-3 font-serif text-lg">新建项目</h2>
          <ProjectForm
            onSubmit={async (input) => {
              await createProject.mutateAsync(input);
            }}
            pending={createProject.isPending}
            error={createProject.error instanceof Error ? createProject.error.message : null}
          />
        </Card>

        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-serif text-lg">我的项目</h2>
            <Badge tone="accent">{projects.data?.length ?? 0} 个</Badge>
          </div>

          {projects.isLoading ? <p className="text-sm text-muted">加载中…</p> : null}
          {projects.isError ? (
            <p className="text-sm text-red-700">加载失败：{projects.error.message}</p>
          ) : null}
          {projects.data && projects.data.length === 0 ? (
            <Card className="text-sm text-muted">还没有项目，先在左侧创建一本小说。</Card>
          ) : null}

          <div className="space-y-3">
            {projects.data?.map((project) => (
              <Link key={project.id} href={`/projects/${project.id}`} className="block">
                <Card className="transition hover:border-accent">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-serif text-lg">{project.title}</h3>
                      <p className="mt-1 line-clamp-2 text-sm text-muted">
                        {project.synopsis || "暂无简介"}
                      </p>
                    </div>
                    <Badge>{project.genre || "未设题材"}</Badge>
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
