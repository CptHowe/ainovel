import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ExportFiles } from "@/components/export-files";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ExportFiles", () => {
  it("lists and deletes export files", async () => {
    vi.spyOn(api, "listExportFiles").mockResolvedValue([
      { name: "长夜-20261212.md", bytes: 2048, modified_at: "2026-12-12T00:00:00" },
    ]);
    const remove = vi.spyOn(api, "deleteExportFile").mockResolvedValue(undefined);
    renderWithQuery(<ExportFiles projectId="p" />);

    expect(await screen.findByText("长夜-20261212.md")).toBeInTheDocument();
    expect(screen.getByText("2 KB")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "删除" }));
    await waitFor(() =>
      expect(remove).toHaveBeenCalledWith("p", "长夜-20261212.md"),
    );
  });
});
