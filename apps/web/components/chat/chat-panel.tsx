"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { PatchCard } from "@/components/chat/patch-card";
import { Button, Input, Textarea } from "@/components/ui";
import { api, streamChat } from "@/lib/api";
import type { ChatMode, Patch } from "@/lib/types";

interface DisplayMessage {
  role: "user" | "assistant";
  content: string;
}

export function ChatPanel({
  projectId,
  onChanged,
}: {
  projectId: string;
  onChanged: () => void;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [mode, setMode] = useState<ChatMode>("guided");
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [input, setInput] = useState("");
  const [assistantText, setAssistantText] = useState("");
  const [patch, setPatch] = useState<Patch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [sessionTitle, setSessionTitle] = useState("");
  const [sessionArchived, setSessionArchived] = useState(false);
  const [showArchived, setShowArchived] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const queryClient = useQueryClient();
  const sessions = useQuery({
    queryKey: ["chat-sessions", projectId, showArchived],
    queryFn: () => api.listSessions(projectId, showArchived),
    enabled: !sessionId,
  });

  const createSession = useMutation({
    mutationFn: (nextMode: ChatMode) => api.createSession(projectId, nextMode),
    onSuccess: (session) => {
      setSessionId(session.id);
      setMode(session.mode as ChatMode);
      setSessionTitle(session.title);
      setSessionArchived(session.archived);
      setMessages([]);
      setPatch(null);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["chat-sessions", projectId] });
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const resumeSession = useMutation({
    mutationFn: (id: string) => api.getSession(projectId, id),
    onSuccess: (detail) => {
      setSessionId(detail.id);
      setMode(detail.mode as ChatMode);
      setSessionTitle(detail.title);
      setSessionArchived(detail.archived);
      setMessages(
        detail.messages
          .filter((message) => message.role !== "tool")
          .map((message) => ({
            role: message.role as "user" | "assistant",
            content: message.content,
          })),
      );
      setPatch(detail.pending_patch);
      setError(null);
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const acceptPatch = useMutation({
    mutationFn: (itemIds: string[]) => api.acceptPatch(patch!.id, itemIds),
    onSuccess: (updated) => {
      setPatch(updated);
      onChanged();
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const rejectPatch = useMutation({
    mutationFn: (itemIds: string[]) => api.rejectPatch(patch!.id, itemIds),
    onSuccess: (updated) => {
      setPatch(updated);
      onChanged();
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const deleteSession = useMutation({
    mutationFn: () => api.deleteSession(projectId, sessionId!),
    onSuccess: () => {
      setSessionId(null);
      setSessionTitle("");
      setSessionArchived(false);
      setMessages([]);
      setPatch(null);
      setConfirmingDelete(false);
      void queryClient.invalidateQueries({ queryKey: ["chat-sessions", projectId] });
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const renameSession = useMutation({
    mutationFn: () =>
      api.updateSession(projectId, sessionId!, { title: titleDraft.trim() }),
    onSuccess: (updated) => {
      setSessionTitle(updated.title);
      setRenaming(false);
      void queryClient.invalidateQueries({ queryKey: ["chat-sessions", projectId] });
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const archiveSession = useMutation({
    mutationFn: () =>
      api.updateSession(projectId, sessionId!, { archived: !sessionArchived }),
    onSuccess: () => {
      setSessionId(null);
      setSessionTitle("");
      setMessages([]);
      setPatch(null);
      setRenaming(false);
      void queryClient.invalidateQueries({ queryKey: ["chat-sessions", projectId] });
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  async function send() {
    const content = input.trim();
    if (!content || !sessionId || busy) {
      return;
    }
    setBusy(true);
    setError(null);
    setPatch(null);
    setAssistantText("");
    setMessages((current) => [...current, { role: "user", content }]);
    setInput("");

    let reply = "";
    try {
      await streamChat(projectId, sessionId, content, (event) => {
        if (event.event === "message_delta") {
          reply += String(event.data.content ?? "");
          setAssistantText(reply);
        } else if (event.event === "patch_created") {
          setPatch(event.data.patch as Patch);
        } else if (event.event === "error") {
          setError(String(event.data.message ?? "对话失败"));
        }
      });
      if (reply) {
        setMessages((current) => [...current, { role: "assistant", content: reply }]);
      }
      if (sessionTitle === "新对话") {
        setSessionTitle(content.slice(0, 30));
      }
      setAssistantText("");
    } catch (streamError) {
      setError(streamError instanceof Error ? streamError.message : "对话失败");
    } finally {
      setBusy(false);
    }
  }

  if (!sessionId) {
    return (
      <div className="space-y-3" data-testid="chat-panel">
        <p className="text-sm text-muted">
          选择一种模式开始。引导式按“立意 → 主题 → 人物 → 世界观 → 势力 → 地点 → 大纲 → 时间线”推进。
        </p>
        {(sessions.data ?? []).length > 0 ? (
          <div className="space-y-1">
            <p className="text-xs text-muted">最近会话</p>
            {(sessions.data ?? []).slice(0, 5).map((session) => (
              <button
                key={session.id}
                type="button"
                onClick={() => resumeSession.mutate(session.id)}
                disabled={resumeSession.isPending}
                className="flex w-full items-center justify-between rounded border border-line px-2 py-1 text-left text-sm hover:border-ink"
              >
                <span className="truncate">{session.title}</span>
                <span className="ml-2 shrink-0 text-xs text-muted">
                  {session.archived ? "已归档 · " : ""}
                  {session.mode === "guided" ? "引导式" : "自由"} ·{" "}
                  {session.updated_at.slice(0, 10)}
                </span>
              </button>
            ))}
          </div>
        ) : null}
        <label className="flex items-center gap-2 text-xs text-muted">
          <input
            type="checkbox"
            checked={showArchived}
            onChange={(event) => setShowArchived(event.target.checked)}
          />
          显示归档会话
        </label>
        {createSession.error ? (
          <p className="text-sm text-red-700">{createSession.error.message}</p>
        ) : null}
        {resumeSession.error ? (
          <p className="text-sm text-red-700">{resumeSession.error.message}</p>
        ) : null}
        <div className="flex gap-2">
          <Button
            onClick={() => createSession.mutate("guided")}
            disabled={createSession.isPending}
          >
            引导式对话
          </Button>
          <Button
            variant="outline"
            onClick={() => createSession.mutate("free")}
            disabled={createSession.isPending}
          >
            自由对话
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-[520px] flex-col gap-2" data-testid="chat-panel">
      <div className="space-y-1">
        <p className="truncate text-sm text-ink">{sessionTitle || "新对话"}</p>
        <div className="flex flex-wrap items-center justify-between gap-1 text-xs text-muted">
          <span>
            {mode === "guided" ? "引导式" : "自由对话"}
            {sessionArchived ? " · 已归档" : ""}
          </span>
          <div className="flex flex-wrap items-center gap-1">
            {renaming ? null : (
              <Button
                variant="ghost"
                onClick={() => {
                  setTitleDraft(sessionTitle);
                  setRenaming(true);
                }}
              >
                重命名
              </Button>
            )}
            <Button
              variant="ghost"
              onClick={() => archiveSession.mutate()}
              disabled={archiveSession.isPending}
            >
              {sessionArchived ? "取消归档" : "归档"}
            </Button>
            {confirmingDelete ? (
              <>
                <span className="text-red-700">确认删除？</span>
                <Button
                  variant="danger"
                  onClick={() => deleteSession.mutate()}
                  disabled={deleteSession.isPending}
                >
                  确认删除
                </Button>
                <Button variant="ghost" onClick={() => setConfirmingDelete(false)}>
                  取消
                </Button>
              </>
            ) : (
              <Button variant="ghost" onClick={() => setConfirmingDelete(true)}>
                删除会话
              </Button>
            )}
            <Button
              variant="ghost"
              onClick={() => {
                setSessionId(null);
                setSessionTitle("");
                setSessionArchived(false);
                setMessages([]);
                setPatch(null);
                setConfirmingDelete(false);
                setRenaming(false);
              }}
            >
              新建会话
            </Button>
          </div>
        </div>
        {renaming ? (
          <div className="flex items-center gap-1">
            <Input
              aria-label="会话标题"
              className="h-8"
              value={titleDraft}
              onChange={(event) => setTitleDraft(event.target.value)}
            />
            <Button
              onClick={() => renameSession.mutate()}
              disabled={renameSession.isPending || !titleDraft.trim()}
            >
              保存
            </Button>
            <Button variant="ghost" onClick={() => setRenaming(false)}>
              取消
            </Button>
          </div>
        ) : null}
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto rounded-md border border-line bg-white/60 p-2">
        {messages.length === 0 && !assistantText ? (
          <p className="text-sm text-muted">还没有消息，先说说你的想法。</p>
        ) : null}
        {messages.map((message, index) => (
          <div
            key={`${message.role}-${index}`}
            className={
              message.role === "user"
                ? "ml-8 rounded-md bg-ink p-2 text-sm text-paper"
                : "mr-8 rounded-md bg-stone-100 p-2 text-sm"
            }
          >
            {message.content}
          </div>
        ))}
        {assistantText ? (
          <div className="mr-8 rounded-md bg-stone-100 p-2 text-sm">{assistantText}</div>
        ) : null}
        {busy && !assistantText ? <p className="text-xs text-muted">思考中…</p> : null}
      </div>

      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {patch ? (
        <PatchCard
          patch={patch}
          onAccept={(ids) => acceptPatch.mutate(ids)}
          onReject={(ids) => rejectPatch.mutate(ids)}
          busy={acceptPatch.isPending || rejectPatch.isPending}
          error={acceptPatch.error?.message ?? rejectPatch.error?.message ?? null}
        />
      ) : null}

      <div className="space-y-1">
        <Textarea
          aria-label="对话输入"
          rows={3}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="描述设定，或让 AI 补全某个人物"
        />
        <Button onClick={send} disabled={busy || !input.trim()}>
          {busy ? "发送中…" : "发送"}
        </Button>
      </div>
    </div>
  );
}
