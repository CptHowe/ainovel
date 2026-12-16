import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LLMConfigDialog } from "@/components/llm-config-dialog";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { LLMConfig } from "@/lib/types";

const baseConfig: LLMConfig = {
  provider: "deepseek",
  provider_label: "DeepSeek",
  base_url: "https://api.deepseek.com/v1",
  model: "deepseek-chat",
  available_models: ["deepseek-chat", "deepseek-reasoner"],
  api_key_configured: false,
  api_key_hint: "",
  api_key_source: "none",
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe("LLMConfigDialog", () => {
  it("保存 DeepSeek API Key 与模型", async () => {
    vi.spyOn(api, "getLlmConfig").mockResolvedValue(baseConfig);
    const update = vi.spyOn(api, "updateLlmConfig").mockResolvedValue({
      ...baseConfig,
      model: "deepseek-reasoner",
      api_key_configured: true,
      api_key_hint: "****test",
      api_key_source: "database",
    });
    const user = userEvent.setup();
    renderWithQuery(<LLMConfigDialog />);

    await user.click(screen.getByRole("button", { name: "模型配置" }));
    expect(await screen.findByRole("dialog", { name: "模型配置" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("API Key"), "sk-test");
    await user.selectOptions(screen.getByLabelText("模型"), "deepseek-reasoner");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({
        provider: "deepseek",
        model: "deepseek-reasoner",
        api_key: "sk-test",
      }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "模型配置" })).not.toBeInTheDocument(),
    );
  });

  it("已配置密钥时留空保存不覆盖原密钥", async () => {
    vi.spyOn(api, "getLlmConfig").mockResolvedValue({
      ...baseConfig,
      api_key_configured: true,
      api_key_hint: "****1234",
      api_key_source: "database",
    });
    const update = vi.spyOn(api, "updateLlmConfig").mockResolvedValue(baseConfig);
    const user = userEvent.setup();
    renderWithQuery(<LLMConfigDialog />);

    await user.click(screen.getByRole("button", { name: "模型配置" }));
    expect(await screen.findByText(/已配置（\*\*\*\*1234）/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ provider: "deepseek", model: "deepseek-chat" }),
    );
  });
});
