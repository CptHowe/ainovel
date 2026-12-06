import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProjectForm } from "./project-form";

describe("ProjectForm", () => {
  it("阻止空书名提交", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<ProjectForm onSubmit={onSubmit} />);

    await user.click(screen.getByRole("button", { name: "创建项目" }));

    expect(await screen.findByText("请输入书名")).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("提交去除首尾空格的书名与默认字段", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<ProjectForm onSubmit={onSubmit} />);

    await user.type(screen.getByLabelText("书名"), "  长夜  ");
    await user.type(screen.getByLabelText("题材"), "玄幻");
    await user.click(screen.getByRole("button", { name: "创建项目" }));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit).toHaveBeenCalledWith({
      title: "长夜",
      genre: "玄幻",
      target_words: null,
      theme: "",
      tone: "",
      pov: "",
      synopsis: "",
    });
  });
});
