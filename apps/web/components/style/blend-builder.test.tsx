import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BlendBuilder } from "@/components/style/blend-builder";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("BlendBuilder", () => {
  it("normalizes weights and creates blend", async () => {
    const blend = vi.spyOn(api, "blendStyleAssets").mockResolvedValue({
      id: "b1",
      project_id: "p",
      source_id: null,
      name: "混合",
      kind: "blend",
      status: "active",
      current_version_id: "v1",
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <BlendBuilder
        projectId="p"
        assets={[
          { id: "a1", project_id: "p", source_id: "s1", name: "A", kind: "source", status: "active", current_version_id: "v1", created_at: "", updated_at: "" },
          { id: "a2", project_id: "p", source_id: "s2", name: "B", kind: "source", status: "active", current_version_id: "v2", created_at: "", updated_at: "" },
        ]}
        onCreated={() => undefined}
      />,
    );
    fireEvent.click(screen.getByLabelText("选择 A"));
    fireEvent.click(screen.getByLabelText("选择 B"));
    fireEvent.change(screen.getByLabelText("混合名称"), { target: { value: "混合" } });
    fireEvent.click(screen.getByRole("button", { name: "创建混合资产" }));
    await waitFor(() => expect(blend).toHaveBeenCalled());
    const [projectId, payload] = blend.mock.calls[0];
    const components = (payload as { components: Array<{ weight: number }> }).components;
    expect(projectId).toBe("p");
    expect(components).toHaveLength(2);
    expect(components[0].weight + components[1].weight).toBeCloseTo(1);
  });
});
