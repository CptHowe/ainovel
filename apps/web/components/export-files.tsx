"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { api } from "@/lib/api";

function downloadHref(projectId: string, filename: string): string {
  return `/api/projects/${projectId}/export/download/${encodeURIComponent(filename)}`;
}

export function ExportFiles({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient();
  const files = useQuery({
    queryKey: ["export-files", projectId],
    queryFn: () => api.listExportFiles(projectId),
  });
  const remove = useMutation({
    mutationFn: (filename: string) => api.deleteExportFile(projectId, filename),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["export-files", projectId] });
    },
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">导出记录</h2>
      {files.isLoading ? <p className="text-xs text-muted">加载中…</p> : null}
      {files.isError ? (
        <p className="text-xs text-red-700">加载失败：{files.error.message}</p>
      ) : null}
      {(files.data ?? []).length === 0 && !files.isLoading ? (
        <p className="text-xs text-muted">还没有导出文件。</p>
      ) : null}
      <ul className="space-y-1 text-xs">
        {(files.data ?? []).slice(0, 8).map((file) => (
          <li key={file.name} className="flex items-center justify-between gap-2">
            <a
              href={downloadHref(projectId, file.name)}
              download={file.name}
              className="truncate underline hover:text-ink"
              title={file.name}
            >
              {file.name}
            </a>
            <div className="flex shrink-0 items-center gap-1">
              <span className="text-muted">{Math.ceil(file.bytes / 1024)} KB</span>
              <Button
                variant="ghost"
                onClick={() => remove.mutate(file.name)}
                disabled={remove.isPending}
              >
                删除
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {remove.error ? (
        <p className="mt-1 text-xs text-red-700">{remove.error.message}</p>
      ) : null}
    </Card>
  );
}
