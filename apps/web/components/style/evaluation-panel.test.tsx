import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { EvaluationPanel } from "@/components/style/evaluation-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("EvaluationPanel", () => {
  it("hides mapping before choice", async () => {
    const choose = vi.spyOn(api, "chooseStyleEvaluation").mockResolvedValue({
      id: "e1",
      asset_id: "a1",
      prompt: "p",
      variant_a_text: "A",
      variant_b_text: "B",
      metrics_json: {},
      preference: "a",
      revealed: true,
      mapping: { a: "candidate", b: "baseline" },
      created_at: "",
    });
    renderWithQuery(
      <EvaluationPanel
        evaluation={{
          id: "e1",
          asset_id: "a1",
          prompt: "写一段雨夜相遇",
          variant_a_text: "A",
          variant_b_text: "B",
          metrics_json: {},
          preference: null,
          revealed: false,
          mapping: null,
          created_at: "",
        }}
        onChanged={() => undefined}
      />,
    );
    expect(screen.queryByText(/candidate/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "A 更像" }));
    await waitFor(() => expect(choose).toHaveBeenCalledWith("e1", "a"));
  });

  it("shows metric rows after reveal", () => {
    renderWithQuery(
      <EvaluationPanel
        evaluation={{
          id: "e1",
          asset_id: "a1",
          prompt: "写一段雨夜相遇",
          variant_a_text: "A",
          variant_b_text: "B",
          metrics_json: { a_distance: 0.1234, candidate_distance: 0.2 },
          preference: "a",
          revealed: true,
          mapping: { a: "candidate", b: "baseline" },
          created_at: "",
        }}
        onChanged={() => undefined}
      />,
    );
    expect(screen.getByText("A 版距离")).toBeInTheDocument();
    expect(screen.getByText("0.1234")).toBeInTheDocument();
    expect(screen.getByText("风格版距离")).toBeInTheDocument();
  });
});
