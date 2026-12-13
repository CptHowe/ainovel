import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ConfirmDeleteButton } from "./ui";

describe("ConfirmDeleteButton", () => {
  it("首次点击只进入确认态，再次点击才执行删除", async () => {
    const onConfirm = vi.fn();
    const user = userEvent.setup();
    render(<ConfirmDeleteButton onConfirm={onConfirm} />);

    await user.click(screen.getByRole("button", { name: "删除" }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "确认删除" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "确认删除" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
