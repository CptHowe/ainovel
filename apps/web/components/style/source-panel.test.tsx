import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SourcePanel } from "@/components/style/source-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { Chapter } from "@/lib/types";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("SourcePanel", () => {
  it("requires rights confirmation before import", async () => {
    const create = vi.spyOn(api, "createStyleSource").mockResolvedValue({
      id: "s1",
      project_id: "p",
      title: "语料",
      source_type: "upload",
      license_note: "授权",
      char_count: 6000,
      status: "imported",
      error: null,
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <SourcePanel
        projectId="p"
        sources={[]}
        onChanged={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("来源标题"), { target: { value: "语料" } });
    fireEvent.change(screen.getByLabelText("语料文本"), {
      target: { value: "语料正文。".repeat(1200) },
    });
    fireEvent.change(screen.getByLabelText("授权说明"), { target: { value: "作者授权" } });
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));
    expect(create).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText("我确认拥有该语料的使用权"));
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));
    await waitFor(() => expect(create).toHaveBeenCalled());
  });

  it("imports only approved chapters", async () => {
    const approved: Chapter = {
      id: "c1",
      project_id: "p",
      outline_node_id: "n1",
      title: "第一章",
      summary: "",
      status: "approved",
      target_words: 1200,
      style_guide_json: {},
      approved_version_id: "v1",
      created_at: "",
      updated_at: "",
    };
    const draft: Chapter = { ...approved, id: "c2", title: "草稿章", status: "drafted", approved_version_id: null };
    vi.spyOn(api, "listChapters").mockResolvedValue([approved, draft]);
    const create = vi.spyOn(api, "createStyleSource").mockResolvedValue({
      id: "s2",
      project_id: "p",
      title: "章节语料",
      source_type: "project_chapters",
      license_note: "",
      char_count: 6000,
      status: "imported",
      error: null,
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(<SourcePanel projectId="p" sources={[]} onChanged={() => undefined} />);

    fireEvent.change(screen.getByLabelText("来源类型"), {
      target: { value: "project_chapters" },
    });
    fireEvent.click(await screen.findByLabelText("选择章节 第一章"));
    expect(screen.queryByLabelText("选择章节 草稿章")).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("我确认拥有该语料的使用权"));
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));

    await waitFor(() => expect(create).toHaveBeenCalled());
    const [, payload] = create.mock.calls[0];
    expect(payload).toMatchObject({
      source_type: "project_chapters",
      chapter_ids: ["c1"],
      rights_confirmed: true,
    });
  });

  it("imports a builtin example", async () => {
    const create = vi.spyOn(api, "createStyleSource").mockResolvedValue({
      id: "s3",
      project_id: "p",
      title: "内置示例：温暖对白",
      source_type: "builtin",
      license_note: "原创示例，CC0",
      char_count: 6000,
      status: "imported",
      error: null,
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(<SourcePanel projectId="p" sources={[]} onChanged={() => undefined} />);

    fireEvent.change(screen.getByLabelText("来源类型"), {
      target: { value: "builtin" },
    });
    fireEvent.click(screen.getByLabelText("内置示例：温暖对白"));
    fireEvent.click(screen.getByLabelText("我确认拥有该语料的使用权"));
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));

    await waitFor(() => expect(create).toHaveBeenCalled());
    const [, payload] = create.mock.calls[0];
    expect(payload).toMatchObject({
      source_type: "builtin",
      example_id: "demo-warm-dialogue",
      rights_confirmed: true,
    });
  });
});
