import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { EvaluationLauncher } from "@/components/style/evaluation-launcher";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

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
});
