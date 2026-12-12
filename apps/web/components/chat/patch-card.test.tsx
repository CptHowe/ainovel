import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { PatchCard } from "./patch-card";
import type { Patch, PatchItem } from "@/lib/types";

function item(partial: Partial<PatchItem> & Pick<PatchItem, "id">): PatchItem {
  return {
    patch_id: "patch-1",
    op: "create",
    kind: "entity",
    target_id: null,
    base_version: null,
    payload_json: { type: "character", name: `角色-${partial.id}` },
    before_json: null,
    status: "pending",
    error: null,
    ...partial,
  };
}

function makePatch(items: PatchItem[]): Patch {
  return {
    id: "patch-1",
    project_id: "project-1",
    session_id: "session-1",
    message_id: "message-1",
    summary: "本批次补充主角",
    status: "pending",
    resolved_at: null,
    items,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("PatchCard", () => {
  it("默认全选并整批采纳", async () => {
    const user = userEvent.setup();
    const onAccept = vi.fn();
    render(
      <PatchCard
        patch={makePatch([item({ id: "a" }), item({ id: "b" })])}
        onAccept={onAccept}
        onReject={vi.fn()}
      />,
    );

    expect(screen.getByText("本批次补充主角")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "全部采纳" }));
    expect(onAccept).toHaveBeenCalledWith(["a", "b"]);
  });

  it("取消勾选后仅采纳所选", async () => {
    const user = userEvent.setup();
    const onAccept = vi.fn();
    render(
      <PatchCard
        patch={makePatch([item({ id: "a" }), item({ id: "b" })])}
        onAccept={onAccept}
        onReject={vi.fn()}
      />,
    );

    await user.click(screen.getByLabelText("选择 角色-b"));
    await user.click(screen.getByRole("button", { name: "采纳所选" }));
    expect(onAccept).toHaveBeenCalledWith(["a"]);
  });

  it("一键重试失败项", async () => {
    const user = userEvent.setup();
    const onAccept = vi.fn();
    render(
      <PatchCard
        patch={makePatch([
          item({ id: "a" }),
          item({ id: "b", status: "failed", error: "version_conflict" }),
        ])}
        onAccept={onAccept}
        onReject={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "重试失败项（1）" }));
    expect(onAccept).toHaveBeenCalledWith(["b"]);
  });

  it("拒绝所选与展示条目错误", async () => {    const user = userEvent.setup();
    const onReject = vi.fn();
    render(
      <PatchCard
        patch={makePatch([
          item({ id: "a", status: "failed", error: "version_conflict: 版本不一致" }),
        ])}
        onAccept={vi.fn()}
        onReject={onReject}
        error="本批变更未写入"
      />,
    );

    expect(screen.getByText("version_conflict: 版本不一致")).toBeInTheDocument();
    expect(screen.getByText("本批变更未写入")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "全部拒绝" }));
    expect(onReject).toHaveBeenCalledWith(["a"]);
  });
});
