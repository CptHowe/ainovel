import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ChatPanel } from "./chat-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

vi.mock("@/lib/api", () => {
  const patch = {
    id: "patch-1",
    project_id: "project-1",
    session_id: "session-1",
    message_id: "message-1",
    summary: "新增主角沈砚",
    status: "pending",
    resolved_at: null,
    items: [
      {
        id: "item-1",
        patch_id: "patch-1",
        op: "create",
        kind: "entity",
        target_id: null,
        base_version: null,
        payload_json: { name: "沈砚" },
        before_json: null,
        status: "pending",
        error: null,
      },
    ],
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  return {
    api: {
      listSessions: vi.fn().mockResolvedValue([]),
      createSession: vi.fn().mockResolvedValue({
        id: "session-1",
        project_id: "project-1",
        mode: "guided",
        current_step: "premise",
        title: "引导式对话",
        archived: false,
      }),
      getSession: vi.fn(),
      updateSession: vi.fn(),
      deleteSession: vi.fn().mockResolvedValue(undefined),
      acceptPatch: vi.fn().mockResolvedValue({ ...patch, status: "accepted" }),
      rejectPatch: vi.fn().mockResolvedValue({ ...patch, status: "rejected" }),
    },
    streamChat: vi.fn(
      async (
        _projectId: string,
        _sessionId: string,
        _content: string,
        onEvent: (event: { event: string; data: Record<string, unknown> }) => void,
      ) => {
        onEvent({ event: "message_delta", data: { content: "已补充。" } });
        onEvent({ event: "patch_created", data: { patch } });
        onEvent({ event: "done", data: {} });
      },
    ),
  };
});

describe("ChatPanel", () => {
  it("创建会话、发送消息并展示补丁卡片", async () => {
    const user = userEvent.setup();
    renderWithQuery(<ChatPanel projectId="project-1" onChanged={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "引导式对话" }));
    await waitFor(() =>
      expect(screen.getByLabelText("对话输入")).toBeInTheDocument(),
    );

    await user.type(screen.getByLabelText("对话输入"), "请补全主角");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText("已补充。")).toBeInTheDocument();
    expect(await screen.findByText("新增主角沈砚")).toBeInTheDocument();
  });

  it("继续最近会话并回载消息", async () => {
    const user = userEvent.setup();
    const session = {
      id: "session-old",
      project_id: "project-1",
      mode: "free" as const,
      current_step: "",
      title: "旧会话",
      archived: false,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    vi.mocked(api.listSessions).mockResolvedValue([session]);
    vi.mocked(api.getSession).mockResolvedValue({
      ...session,
      messages: [
        {
          id: "m1",
          session_id: session.id,
          role: "user",
          content: "旧问题",
          tool_calls_json: null,
          patch_id: null,
          created_at: "",
          updated_at: "",
        },
        {
          id: "m2",
          session_id: session.id,
          role: "assistant",
          content: "旧回答",
          tool_calls_json: null,
          patch_id: null,
          created_at: "",
          updated_at: "",
        },
      ],
      pending_patch: null,
    });
    renderWithQuery(<ChatPanel projectId="project-1" onChanged={vi.fn()} />);

    await user.click(await screen.findByRole("button", { name: /旧会话/ }));
    expect(await screen.findByText("旧问题")).toBeInTheDocument();
    expect(screen.getByText("旧回答")).toBeInTheDocument();
  });

  it("删除会话需要二次确认", async () => {
    const user = userEvent.setup();
    renderWithQuery(<ChatPanel projectId="project-1" onChanged={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "引导式对话" }));
    await waitFor(() => expect(screen.getByLabelText("对话输入")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "删除会话" }));
    expect(screen.getByText("确认删除？")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "确认删除" }));
    await waitFor(() =>
      expect(api.deleteSession).toHaveBeenCalledWith("project-1", "session-1"),
    );
  });

  it("重命名并归档会话", async () => {
    const user = userEvent.setup();
    const session = {
      id: "session-1",
      project_id: "project-1",
      mode: "guided" as const,
      current_step: "premise",
      title: "引导式对话",
      archived: false,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    vi.mocked(api.updateSession)
      .mockResolvedValueOnce({ ...session, title: "雪夜对话" })
      .mockResolvedValueOnce({ ...session, title: "雪夜对话", archived: true });
    renderWithQuery(<ChatPanel projectId="project-1" onChanged={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "引导式对话" }));
    await waitFor(() => expect(screen.getByLabelText("对话输入")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "重命名" }));
    const title = screen.getByLabelText("会话标题");
    await user.clear(title);
    await user.type(title, "雪夜对话");
    await user.click(screen.getByRole("button", { name: "保存" }));
    await waitFor(() =>
      expect(api.updateSession).toHaveBeenCalledWith("project-1", "session-1", {
        title: "雪夜对话",
      }),
    );
    expect(await screen.findByText("雪夜对话")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "归档" }));
    await waitFor(() =>
      expect(api.updateSession).toHaveBeenCalledWith("project-1", "session-1", {
        archived: true,
      }),
    );
  });
});
