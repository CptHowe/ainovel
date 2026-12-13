import { expect, test, type Page } from "@playwright/test";

async function seedProject(page: Page): Promise<string> {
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
  return projectId;
}

const viewports = [
  { name: "phone", width: 390, height: 844 },
  { name: "small", width: 360, height: 640 },
  { name: "landscape", width: 844, height: 390 },
  { name: "tablet", width: 768, height: 1024 },
];

for (const viewport of viewports) {
  test(`${viewport.name} 视口核心页面无横向溢出`, async ({ page }) => {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    const projectId = await seedProject(page);
    const paths = [
      "/",
      `/projects/${projectId}`,
      `/projects/${projectId}/write`,
      `/projects/${projectId}/style`,
    ];

    const manifest = await page.request.get("/manifest.webmanifest");
    expect(manifest.ok()).toBeTruthy();
    expect((await manifest.json()).display).toBe("standalone");
    const icon = await page.request.get("/icons/icon-192.png");
    expect(icon.ok()).toBeTruthy();

    await page.goto(`/projects/${projectId}`);
    const nav = page.getByRole("navigation", { name: "移动端导航" });
    if (viewport.width < 768) {
      await expect(nav).toBeVisible();
      await expect(page.getByText("单指拖动，双指缩放")).toBeVisible();
      await nav.getByRole("link", { name: "写作" }).click();
      await expect(page).toHaveURL(new RegExp(`/projects/${projectId}/write$`));
    } else {
      await expect(nav).toBeHidden();
      await expect(page.getByText("单指拖动，双指缩放")).toBeHidden();
    }

    for (const path of paths) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `${path} 横向溢出 ${overflow}px`).toBeLessThanOrEqual(1);
    }
  });
}

test("200% 文字放大后核心页面无横向溢出", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const projectId = await seedProject(page);
  const paths = [
    "/",
    `/projects/${projectId}`,
    `/projects/${projectId}/write`,
    `/projects/${projectId}/style`,
  ];

  for (const path of paths) {
    await page.goto(path);
    await page.addStyleTag({ content: "html { font-size: 32px !important; }" });
    await page.waitForTimeout(300);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `${path} 放大后横向溢出 ${overflow}px`).toBeLessThanOrEqual(1);
  }
});
