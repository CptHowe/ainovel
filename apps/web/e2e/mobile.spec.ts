import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("移动端核心页面无横向溢出", async ({ page }) => {
  const project = await page.request.post("/api/projects", {
    data: { title: "移动端验收" },
  });
  const projectId = (await project.json()).id as string;
  await page.request.post(`/api/projects/${projectId}/entities`, {
    data: { type: "character", name: "沈砚", summary: "刀客" },
  });
  const volume = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一卷", kind: "volume" },
  });
  const volumeId = (await volume.json()).id as string;
  const chapterNode = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章 雪夜", kind: "chapter", parent_id: volumeId },
  });
  const chapterNodeId = (await chapterNode.json()).id as string;
  await page.request.post(`/api/projects/${projectId}/chapters`, {
    data: { outline_node_id: chapterNodeId, target_words: 1200 },
  });

  const paths = [
    "/",
    `/projects/${projectId}`,
    `/projects/${projectId}/write`,
    `/projects/${projectId}/style`,
  ];
  await page.goto(`/projects/${projectId}`);
  await expect(page.getByText("单指拖动，双指缩放")).toBeVisible();

  for (const path of paths) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `${path} 横向溢出 ${overflow}px`).toBeLessThanOrEqual(1);
  }
});
