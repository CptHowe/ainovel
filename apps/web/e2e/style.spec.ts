import { expect, test, type Page } from "@playwright/test";

async function importSource(page: Page, projectId: string, title: string, text: string) {
  const source = await page.request.post(`/api/projects/${projectId}/style/sources`, {
    data: {
      title,
      source_type: "upload",
      content: text,
      license_note: "作者本人授权",
      rights_confirmed: true,
    },
  });
  expect(source.ok()).toBeTruthy();
  const sourceId = (await source.json()).id;
  const job = await page.request.post(`/api/style/sources/${sourceId}/analyze`);
  expect(job.ok()).toBeTruthy();
  const jobId = (await job.json()).id;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/style/jobs/${jobId}`);
    if ((await detail.json()).status === "succeeded") {
      return sourceId;
    }
    await page.waitForTimeout(100);
  }
  throw new Error("分析未完成");
}

test("导入语料 → 混合 → 应用 → 盲评", async ({ page }) => {  const project = await page.request.post("/api/projects", { data: { title: "文风端到端" } });
  const projectId = (await project.json()).id as string;
  const node = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章", kind: "chapter" },
  });
  const nodeId = (await node.json()).id as string;
  const chapter = await page.request.post(`/api/projects/${projectId}/chapters`, {
    data: { outline_node_id: nodeId, target_words: 1200 },
  });
  const chapterId = (await chapter.json()).id as string;

  const text = ("沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n").repeat(300);
  const first = await importSource(page, projectId, "语料 A", text);
  const second = await importSource(page, projectId, "语料 B", text + "。");

  const assets = await page.request.get(`/api/projects/${projectId}/style/assets`);
  const assetIds = (await assets.json()).map((asset: { id: string }) => asset.id);
  expect(assetIds.length).toBeGreaterThanOrEqual(2);

  const blend = await page.request.post(`/api/projects/${projectId}/style/assets/blend`, {
    data: {
      name: "混合风格",
      components: [
        { asset_id: assetIds[0], weight: 0.6 },
        { asset_id: assetIds[1], weight: 0.4 },
      ],
    },
  });
  expect(blend.ok()).toBeTruthy();
  const blendId = (await blend.json()).id as string;

  const guide = await page.request.get(`/api/style/assets/${blendId}/style-guide`);
  const guideBody = await guide.json();
  const updated = await page.request.patch(`/api/chapters/${chapterId}`, {
    data: { style_guide: guideBody },
  });
  expect(updated.ok()).toBeTruthy();

  const run = await page.request.post(`/api/chapters/${chapterId}/runs`, {
    data: { max_revision_rounds: 0 },
  });
  expect(run.ok()).toBeTruthy();
  const runId = (await run.json()).id as string;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/runs/${runId}`);
    const status = (await detail.json()).status;
    if (status === "succeeded") {
      break;
    }
    if (status === "failed") {
      throw new Error("应用风格后的章节生成失败");
    }
    await page.waitForTimeout(100);
  }

  const evaluation = await page.request.post(`/api/style/assets/${blendId}/evaluations`, {
    data: { prompt: "写一段雨夜客栈的相遇，800 字。", target_words: 800 },
  });
  expect(evaluation.ok()).toBeTruthy();
  const evaluationId = (await evaluation.json()).id as string;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/style/evaluations/${evaluationId}`);
    const body = await detail.json();
    if (body.variant_a_text) {
      expect(body.revealed).toBe(false);
      const chosen = await page.request.post(`/api/style/evaluations/${evaluationId}/choose`, {
        data: { preference: "a" },
      });
      expect(chosen.ok()).toBeTruthy();
      expect((await chosen.json()).revealed).toBe(true);
      expect(first).toBeTruthy();
      expect(second).toBeTruthy();
      return;
    }
    await page.waitForTimeout(100);
  }
  throw new Error("评测未完成");
});

test("页面操作：导入语料 → 分析 → 应用章节 → 盲评", async ({ page }) => {
  const project = await page.request.post("/api/projects", {
    data: { title: "文风界面端到端" },
  });
  const projectId = (await project.json()).id as string;
  const node = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章", kind: "chapter" },
  });
  const nodeId = (await node.json()).id as string;
  const chapter = await page.request.post(`/api/projects/${projectId}/chapters`, {
    data: { outline_node_id: nodeId, target_words: 1200 },
  });
  const chapterId = (await chapter.json()).id as string;

  await page.goto(`/projects/${projectId}/style`);
  await expect(page.getByRole("heading", { name: "文风库" })).toBeVisible();

  await page.getByLabel("来源标题").fill("界面语料");
  await page
    .getByLabel("语料文本")
    .fill("沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n".repeat(300));
  await page.getByLabel("授权说明").fill("作者本人授权");
  await page.getByLabel("我确认拥有该语料的使用权").check();
  await page.getByRole("button", { name: "导入语料" }).click();

  await page.getByRole("button", { name: "分析", exact: true }).click();
  await expect(page.getByText("ready", { exact: true })).toBeVisible({
    timeout: 30_000,
  });

  await page.getByRole("button", { name: /界面语料/ }).click();
  await expect(page.getByText("平均句长")).toBeVisible();
  await page.getByLabel("目标章节").selectOption(chapterId);
  await expect(page.getByText("当前风格：无")).toBeVisible();
  await page.getByLabel("确认覆盖当前章节风格").check();
  await page.getByRole("button", { name: "应用风格" }).click();
  await expect(page.getByText(/已应用「/)).toBeVisible({ timeout: 10_000 });

  await page.getByRole("button", { name: "开始盲评" }).click();
  await expect(page.getByRole("button", { name: "A 更像" })).toBeVisible({
    timeout: 30_000,
  });
  await page.getByRole("button", { name: "A 更像" }).click();
  await expect(page.getByText(/^A：/)).toBeVisible({ timeout: 10_000 });
});
