import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ManuscriptPanel } from "@/components/writing/manuscript-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("ManuscriptPanel", () => {
  it("saves draft content", async () => {
    const update = vi.spyOn(api, "updateVersion").mockResolvedValue({
      id: "v1",
      chapter_id: "c1",
      version: 1,
      word_count: 8,
      status: "draft",
      created_at: "",
      content: "新正文",
      plan_json: {},
      review_json: {},
      metrics_json: {},
    });
    renderWithQuery(
      <ManuscriptPanel
        chapterId="c1"
        versions={[
          {
            id: "v1",
            chapter_id: "c1",
            version: 1,
            word_count: 4,
            status: "draft",
            created_at: "",
          },
        ]}
        version={{
          id: "v1",
          chapter_id: "c1",
          version: 1,
          word_count: 4,
          status: "draft",
          created_at: "",
          content: "旧正文",
          plan_json: {},
          review_json: {},
          metrics_json: {},
        }}
        onChanged={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("正文"), {
      target: { value: "新正文" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存草稿" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith("v1", "新正文"));
  });
});
