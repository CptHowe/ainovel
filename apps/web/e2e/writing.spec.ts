import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

test("创建章节 → 生成 → 定稿 → 导出正文", async ({ page }) => {
  const projectResponse = await page.request.post("/api/projects", {
    data: { title: "写作端到端" },
  });
  expect(projectResponse.ok()).toBeTruthy();
  const projectId = (await projectResponse.json()).id as string;

  const nodeResponse = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章 雪夜", kind: "chapter" },
  });
  expect(nodeResponse.ok()).toBeTruthy();
  const nodeId = (await nodeResponse.json()).id as string;

  const chapterResponse = await page.request.post(
    `/api/projects/${projectId}/chapters`,
    { data: { outline_node_id: nodeId, target_words: 3000 } },
  );
  expect(chapterResponse.ok()).toBeTruthy();

  await page.goto(`/projects/${projectId}/write`);
  await page.getByRole("button", { name: /第一章 雪夜/ }).click();
  await expect(page.getByRole("heading", { name: "细纲" })).toBeVisible();

  await page.getByRole("button", { name: "生成本章" }).click();
  await expect(page.getByText("succeeded", { exact: true }).first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByLabel("正文")).not.toHaveValue("", { timeout: 30_000 });

  await page.getByRole("button", { name: "定稿" }).click();
  await expect(page.getByText("已定稿")).toBeVisible({ timeout: 10_000 });

  const exportResponse = await page.request.post(
    `/api/projects/${projectId}/export`,
    { data: { format: "markdown" } },
  );
  expect(exportResponse.ok()).toBeTruthy();
  const path = (await exportResponse.json()).path as string;
  const text = await readFile(path, "utf-8");
  expect(text).toContain("## 正文");
  expect(text).toContain("第一章 雪夜");
});
