import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ExtractProjectDialog } from "@/components/extract-project-dialog";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type {
  BibleExtraction,
  ExtractionMergeResult,
  Project,
  ProjectExtractionPreview,
} from "@/lib/types";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

const extraction: BibleExtraction = {
  title: "长夜将明",
  genre: "玄幻",
  theme: "信念与代价",
  tone: "冷峻",
  pov: "第三人称限知",
  synopsis: "边城刀客沈砚卷入旧案。",
  entities: [
    {
      type: "character",
      name: "沈砚",
      aliases: ["阿砚"],
      summary: "边城刀客",
      attributes: {},
    },
    {
      type: "character",
      name: "苏晚",
      aliases: [],
      summary: "药铺掌柜",
      attributes: {},
    },
    {
      type: "location",
      name: "边城",
      aliases: [],
      summary: "北境边城",
      attributes: {},
    },
  ],
  relations: [
    {
      source: "沈砚",
      target: "苏晚",
      type: "ally",
      label: "旧识",
      description: "",
      directed: false,
      strength: 4,
    },
  ],
};

const project: Project = {
  id: "p1",
  title: "长夜将明",
  genre: "玄幻",
  target_words: null,
  theme: "信念与代价",
  tone: "冷峻",
  pov: "第三人称限知",
  synopsis: "边城刀客沈砚卷入旧案。",
  created_at: "",
  updated_at: "",
};

afterEach(() => {
  vi.restoreAllMocks();
  push.mockReset();
});

describe("ExtractProjectDialog", () => {
  it("从文字提取预览并确认创建项目", async () => {
    const extract = vi.spyOn(api, "extractBible").mockResolvedValue(extraction);
    const commit = vi
      .spyOn(api, "createProjectFromExtraction")
      .mockResolvedValue(project);
    const user = userEvent.setup();
    renderWithQuery(<ExtractProjectDialog />);

    await user.click(screen.getByRole("button", { name: "从文字提取" }));
    expect(await screen.findByRole("dialog", { name: "从文字提取项目" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("小说文字"), "边城刀客沈砚与药铺掌柜苏晚是旧识。");
    await user.click(screen.getByRole("button", { name: "提取设定" }));

    await waitFor(() =>
      expect(extract).toHaveBeenCalledWith("边城刀客沈砚与药铺掌柜苏晚是旧识。"),
    );
    expect(await screen.findByText("长夜将明")).toBeInTheDocument();
    expect(screen.getByText("旧识")).toBeInTheDocument();
    expect(screen.getByText("边城刀客")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "确认创建项目" }));
    await waitFor(() => expect(commit).toHaveBeenCalledWith(extraction));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/projects/p1"));
  });

  it("提取失败时显示错误信息", async () => {
    vi.spyOn(api, "extractBible").mockRejectedValue(new Error("模型返回内容无法解析，请重试"));
    const user = userEvent.setup();
    renderWithQuery(<ExtractProjectDialog />);

    await user.click(screen.getByRole("button", { name: "从文字提取" }));
    await user.type(screen.getByLabelText("小说文字"), "一段文字");
    await user.click(screen.getByRole("button", { name: "提取设定" }));

    expect(await screen.findByText("模型返回内容无法解析，请重试")).toBeInTheDocument();
  });

  it("在项目内增量吸收新设定", async () => {
    const preview: ProjectExtractionPreview = {
      ...extraction,
      entities: [
        {
          type: "character",
          name: "顾七",
          aliases: ["七叔"],
          summary: "沈砚的师父",
          attributes: {},
        },
      ],
      relations: [
        {
          source: "顾七",
          target: "沈砚",
          type: "mentor",
          label: "师徒",
          description: "",
          directed: true,
          strength: 5,
        },
      ],
      skipped_entities: 1,
      skipped_relations: 2,
    };
    const mergeResult: ExtractionMergeResult = {
      project_id: "p1",
      added_entities: 1,
      added_relations: 1,
      skipped_entities: 0,
      skipped_relations: 0,
      updated_fields: ["synopsis"],
    };
    const extract = vi.spyOn(api, "extractProjectBible").mockResolvedValue(preview);
    const merge = vi.spyOn(api, "mergeProjectExtraction").mockResolvedValue(mergeResult);
    const onChanged = vi.fn();
    const user = userEvent.setup();
    renderWithQuery(<ExtractProjectDialog projectId="p1" onChanged={onChanged} />);

    await user.click(screen.getByRole("button", { name: "从文字提取" }));
    expect(await screen.findByText("从文字吸收新设定")).toBeInTheDocument();
    await user.type(screen.getByLabelText("小说文字"), "顾七是沈砚的师父。");
    await user.click(screen.getByRole("button", { name: "提取设定" }));

    await waitFor(() => expect(extract).toHaveBeenCalledWith("p1", "顾七是沈砚的师父。"));
    expect(
      await screen.findByText("已自动跳过 1 个已有实体、2 条已有关系。"),
    ).toBeInTheDocument();
    expect(screen.getByText("顾七")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "确认吸收设定" }));
    await waitFor(() => expect(merge).toHaveBeenCalledWith("p1", preview));
    expect(await screen.findByText("已吸收新设定")).toBeInTheDocument();
    expect(screen.getByText("已补充项目字段：synopsis")).toBeInTheDocument();
    expect(onChanged).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "完成" }));
    expect(screen.queryByRole("dialog", { name: "从文字提取项目" })).not.toBeInTheDocument();
  });
});
