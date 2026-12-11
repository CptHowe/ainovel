import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BlendBuilder } from "@/components/style/blend-builder";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { StyleAsset, StyleAssetDetail } from "@/lib/types";

const assets: StyleAsset[] = [
  { id: "a1", project_id: "p", source_id: "s1", name: "A", kind: "source", status: "active", current_version_id: "v1", created_at: "", updated_at: "" },
  { id: "a2", project_id: "p", source_id: "s2", name: "B", kind: "source", status: "active", current_version_id: "v2", created_at: "", updated_at: "" },
];

function detailFor(asset: StyleAsset): StyleAssetDetail {
  return {
    ...asset,
    components: [],
    version: {
      id: asset.current_version_id!,
      asset_id: asset.id,
      version: 1,
      stats_json: {
        char_count: 6000,
        sentence_mean: 18,
        sentence_stdev: 4,
        dialogue_ratio: 0.3,
        paragraph_mean: 60,
        lexical_diversity: 0.4,
        punctuation_ratios: {},
        top_4grams: [],
      },
      profile_json: {
        summary: "",
        narrative_distance: "",
        diction: "",
        syntax: "",
        dialogue: "",
        imagery: "",
        pacing: "",
        rules_do: ["动作先行"],
        rules_dont: [],
        lexicon: [],
        banned_phrases: [],
        confidence: "high",
      },
      style_guide_json: {
        name: asset.name,
        source: "",
        summary: "",
        narrative_rules: [],
        style_examples: [],
        lexicon: [],
        anti_patterns: [],
        banned_phrases: [],
        dialogue_ratio: [0.2, 0.4],
        sentence_length: [10, 30],
        target_words: null,
        extra_rules: [],
      },
      snippets_json: [],
      confidence: "high",
      note: "",
      created_at: "",
    },
  };
}

describe("BlendBuilder", () => {
  it("normalizes weights, previews and creates blend", async () => {
    vi.spyOn(api, "getStyleAsset").mockImplementation(async (assetId) =>
      detailFor(assets.find((asset) => asset.id === assetId)!),
    );
    const blend = vi.spyOn(api, "blendStyleAssets").mockResolvedValue({
      id: "b1",
      project_id: "p",
      source_id: null,
      name: "混合",
      kind: "blend",
      status: "active",
      current_version_id: "v1",
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <BlendBuilder projectId="p" assets={assets} onCreated={() => undefined} />,
    );
    fireEvent.click(screen.getByLabelText("选择 A"));
    fireEvent.click(screen.getByLabelText("选择 B"));
    await waitFor(() => expect(screen.getAllByText("50%")).toHaveLength(2));
    expect(await screen.findByText(/平均句长 18/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("混合名称"), { target: { value: "混合" } });
    fireEvent.click(screen.getByRole("button", { name: "创建混合资产" }));
    await waitFor(() => expect(blend).toHaveBeenCalled());
    const [projectId, payload] = blend.mock.calls[0];
    const components = (payload as { components: Array<{ weight: number }> }).components;
    expect(projectId).toBe("p");
    expect(components).toHaveLength(2);
    expect(components[0].weight + components[1].weight).toBeCloseTo(1);
  });
});
