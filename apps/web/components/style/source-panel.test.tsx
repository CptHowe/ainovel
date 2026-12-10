import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SourcePanel } from "@/components/style/source-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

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
});
