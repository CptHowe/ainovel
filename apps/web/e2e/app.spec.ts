import { expect, test } from "@playwright/test";

test("创建项目 → 补全设定 → 图谱 → 对话采纳 → 导出", async ({ page }) => {
  await page.goto("/");

  await page.getByLabel("书名").fill("端到端小说");
  await page.getByRole("button", { name: "创建项目" }).click();
  await page.getByRole("link", { name: /端到端小说/ }).click();
  await expect(page.getByRole("heading", { name: "端到端小说" })).toBeVisible();

  await page.getByLabel("名称").fill("测试角色");
  await page.getByRole("button", { name: "新增实体" }).click();
  await expect(page.getByText("测试角色").first()).toBeVisible();

  await page.getByRole("button", { name: "事件", exact: true }).click();
  await page.getByLabel("标题").fill("开篇");
  await page.getByRole("button", { name: "新增事件" }).click();
  await expect(page.getByText("开篇").first()).toBeVisible();

  await page.getByRole("button", { name: "图谱", exact: true }).click();
  await expect(page.getByTestId("graph-panel")).toBeVisible();
  await expect(page.getByTestId("graph-panel").getByText("开篇").first()).toBeVisible();

  await page.getByRole("button", { name: "AI 对话", exact: true }).click();
  await page.getByRole("button", { name: "引导式对话" }).click();
  await page.getByLabel("对话输入").fill("请补全主角");
  await page.getByRole("button", { name: "发送" }).click();
  await expect(page.getByText("新增主角沈砚")).toBeVisible();
  await page.getByRole("button", { name: "全部采纳" }).click();
  await expect(page.getByText("沈砚").first()).toBeVisible();

  await page.getByRole("button", { name: "导出 Markdown" }).click();
  await expect(page.getByTestId("export-result")).toContainText(".md");
});
