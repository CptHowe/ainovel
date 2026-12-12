import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { EvaluationLauncher } from "@/components/style/evaluation-launcher";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { StyleEvaluation } from "@/lib/types";

function evaluation(partial: Partial<StyleEvaluation> & Pick<StyleEvaluation, "id" | "prompt">): StyleEvaluation {
  return {
    asset_id: "a1",
    variant_a_text: "A",
    variant_b_text: "B",
    metrics_json: {},
    preference: null,
    revealed: false,
    mapping: null,
    created_at: "2026-01-01T00:00:00Z",
    ...partial,
  };
}

describe("EvaluationLauncher", () => {
  it("passes editable prompt and target words", async () => {
    const evaluate = vi.spyOn(api, "evaluateStyleAsset").mockResolvedValue({
      id: "e1",
      asset_id: "a1",
      prompt: "写一段雪夜客栈的相遇。",
      variant_a_text: "",
      variant_b_text: "",
      metrics_json: {},
      preference: null,
      revealed: false,
      mapping: null,
      created_at: "",
    });
    renderWithQuery(
      <EvaluationLauncher
        assetId="a1"
        history={[]}
        onCreated={() => undefined}
        onSelect={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("评测提示词"), {
      target: { value: "写一段雪夜客栈的相遇。" },
    });
    fireEvent.change(screen.getByLabelText("评测目标字数"), {
      target: { value: "900" },
    });
    fireEvent.click(screen.getByRole("button", { name: "开始盲评" }));
    await waitFor(() =>
      expect(evaluate).toHaveBeenCalledWith("a1", "写一段雪夜客栈的相遇。", 900),
    );
  });

  it("filters history by revealed state", () => {
    renderWithQuery(
      <EvaluationLauncher
        assetId="a1"
        history={[
          evaluation({ id: "e1", prompt: "已揭示的评测", revealed: true, preference: "a" }),
          evaluation({ id: "e2", prompt: "未揭示的评测" }),
        ]}
        onCreated={() => undefined}
        onSelect={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("盲评历史筛选"), {
      target: { value: "hidden" },
    });
    expect(screen.getByText("未揭示的评测")).toBeInTheDocument();
    expect(screen.queryByText("已揭示的评测")).not.toBeInTheDocument();
  });
});
