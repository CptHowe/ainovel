import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BibleEditor } from "@/components/bible-editor";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { Bible } from "@/lib/types";

const bible: Bible = {
  project: {
    id: "p1",
    title: "旧书名",
    genre: "玄幻",
    target_words: 100000,
    theme: "",
    tone: "",
    pov: "",
    synopsis: "旧简介",
    created_at: "",
    updated_at: "",
  },
  entities: [],
  relations: [],
  events: [],
  outline: [],
  completeness: { overall: 0, sections: [] },
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe("BibleEditor 项目信息", () => {
  it("可以修改并保存项目简介", async () => {
    const update = vi.spyOn(api, "updateProject").mockResolvedValue({
      ...bible.project,
      synopsis: "新简介",
    });
    const onChanged = vi.fn();
    const user = userEvent.setup();
    renderWithQuery(<BibleEditor projectId="p1" bible={bible} onChanged={onChanged} />);

    await user.click(screen.getByRole("button", { name: "项目信息" }));
    const synopsis = screen.getByLabelText("简介");
    await user.clear(synopsis);
    await user.type(synopsis, "新简介");
    await user.click(screen.getByRole("button", { name: "保存项目信息" }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith("p1", {
        title: "旧书名",
        genre: "玄幻",
        target_words: 100000,
        theme: "",
        tone: "",
        pov: "",
        synopsis: "新简介",
      }),
    );
    expect(onChanged).toHaveBeenCalled();
  });

  it("书名不能为空", async () => {
    const update = vi.spyOn(api, "updateProject");
    const user = userEvent.setup();
    renderWithQuery(
      <BibleEditor projectId="p1" bible={bible} onChanged={() => undefined} />,
    );

    await user.click(screen.getByRole("button", { name: "项目信息" }));
    await user.clear(screen.getByLabelText("书名"));
    await user.click(screen.getByRole("button", { name: "保存项目信息" }));

    expect(await screen.findByText("请输入书名")).toBeInTheDocument();
    expect(update).not.toHaveBeenCalled();
  });
});
