import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApplyToChapter } from "@/components/style/apply-to-chapter";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { Chapter, StyleGuidePayload } from "@/lib/types";

const chapter: Chapter = {
  id: "c1",
  project_id: "p",
  outline_node_id: "n1",
  title: "第一章",
  summary: "",
  status: "planned",
  target_words: 1200,
  style_guide_json: { name: "旧风格" },
  approved_version_id: null,
  created_at: "",
  updated_at: "",
};

const guide: StyleGuidePayload = {
  name: "新风格",
  source: "style_asset:a1@v1",
  summary: "冷峻",
  narrative_rules: ["动作先行"],
  style_examples: [],
  lexicon: [],
  anti_patterns: [],
  banned_phrases: [],
  dialogue_ratio: [0.2, 0.6],
  sentence_length: [10, 35],
  target_words: null,
  extra_rules: [],
};

describe("ApplyToChapter", () => {
  it("shows current style and requires overwrite confirmation", async () => {
    vi.spyOn(api, "listChapters").mockResolvedValue([chapter]);
    const exportGuide = vi.spyOn(api, "exportStyleGuide").mockResolvedValue(guide);
    const update = vi.spyOn(api, "updateChapter").mockResolvedValue(chapter);
    renderWithQuery(<ApplyToChapter projectId="p" assetId="a1" />);

    const select = await screen.findByLabelText("目标章节");
    await screen.findByRole("option", { name: "第一章" });
    fireEvent.change(select, { target: { value: "c1" } });

    expect(screen.getByText("当前风格：旧风格")).toBeInTheDocument();
    const apply = screen.getByRole("button", { name: "应用风格" }) as HTMLButtonElement;
    expect(apply.disabled).toBe(true);

    fireEvent.click(screen.getByLabelText("确认覆盖当前章节风格"));
    fireEvent.click(apply);

    await waitFor(() => expect(update).toHaveBeenCalled());
    expect(exportGuide).toHaveBeenCalledWith("a1");
    expect(update).toHaveBeenCalledWith("c1", { style_guide: guide });
  });
});
