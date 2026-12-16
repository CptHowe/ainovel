"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button, Card, Input, Label, Select } from "@/components/ui";
import { api } from "@/lib/api";
import type { LLMConfig } from "@/lib/types";

function LLMConfigForm({ config, onClose }: { config: LLMConfig; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [model, setModel] = useState(config.model);
  const [apiKey, setApiKey] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.updateLlmConfig({
        provider: "deepseek",
        model,
        ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
      }),
    onSuccess: (data) => {
      queryClient.setQueryData(["llm-config"], data);
      onClose();
    },
  });
  const keyStatus = config.api_key_configured
    ? config.api_key_hint
      ? `已配置（${config.api_key_hint}）`
      : config.api_key_source === "environment"
        ? "已由环境变量配置"
        : "已配置"
    : "未配置";

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
      className="w-full max-w-md rounded-xl border border-line bg-paper p-5 shadow-xl"
    >
      <h2 className="font-serif text-lg">模型配置</h2>
      <p className="mt-1 text-xs text-muted">配置后立即用于对话、写作与文风分析。</p>
      <div className="mt-4 space-y-3">
        <div>
          <Label htmlFor="llm-provider">供应商</Label>
          <Select id="llm-provider" value="deepseek" disabled>
            <option value="deepseek">{config.provider_label}</option>
          </Select>
          <p className="mt-1 text-xs text-muted">Base URL：{config.base_url}</p>
        </div>
        <div>
          <Label htmlFor="llm-api-key">API Key</Label>
          <Input
            id="llm-api-key"
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder={
              config.api_key_configured ? "已配置，留空保持不变" : "请输入 DeepSeek API Key"
            }
          />
          <p className="mt-1 text-xs text-muted">当前状态：{keyStatus}</p>
        </div>
        <div>
          <Label htmlFor="llm-model">模型</Label>
          <Select
            id="llm-model"
            value={model}
            onChange={(event) => setModel(event.target.value)}
          >
            {config.available_models.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </Select>
        </div>
        {save.error ? <p className="text-xs text-danger">{save.error.message}</p> : null}
      </div>
      <div className="mt-5 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>
          取消
        </Button>
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "保存中…" : "保存"}
        </Button>
      </div>
    </form>
  );
}

function LLMConfigModal({ onClose }: { onClose: () => void }) {
  const config = useQuery({ queryKey: ["llm-config"], queryFn: api.getLlmConfig });
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4">
      <div role="dialog" aria-modal="true" aria-label="模型配置">
        {config.isLoading ? (
          <Card className="w-full max-w-md text-sm text-muted">加载中…</Card>
        ) : null}
        {config.isError ? (
          <Card className="w-full max-w-md space-y-3 text-sm text-danger">
            <p>加载配置失败：{config.error.message}</p>
            <Button variant="outline" onClick={onClose}>
              关闭
            </Button>
          </Card>
        ) : null}
        {config.data ? <LLMConfigForm config={config.data} onClose={onClose} /> : null}
      </div>
    </div>
  );
}

export function LLMConfigDialog() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        模型配置
      </Button>
      {open ? <LLMConfigModal onClose={() => setOpen(false)} /> : null}
    </>
  );
}
