import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ImportStyleGuide } from "@/components/style/import-style-guide";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ImportStyleGuide", () => {
  it("imports parsed style guide JSON", async () => {
    const importGuide = vi.spyOn(api, "importStyleGuide").mockResolvedValue({
      id: "a1",
      project_id: "p",
      source_id: null,
      name: "外部风格",
      kind: "imported",
      status: "active",
      current_version_id: "v1",
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <ImportStyleGuide projectId="p" onCreated={() => undefined} />,
    );
    fireEvent.change(screen.getByLabelText("导入风格名称"), {
      target: { value: "外部风格" },
    });
    fireEvent.change(screen.getByLabelText("StyleGuide JSON"), {
      target: { value: '{"summary":"冷峻","dialogue_ratio":[0.2,0.6]}' },
    });
    fireEvent.click(screen.getByRole("button", { name: "导入风格" }));
    await waitFor(() => expect(importGuide).toHaveBeenCalled());
    const [projectId, payload] = importGuide.mock.calls[0];
    expect(projectId).toBe("p");
    expect(payload).toEqual({
      name: "外部风格",
      style_guide: {
        summary: "冷峻",
        dialogue_ratio: [0.2, 0.6],
        name: "外部风格",
      },
    });
  });
});
