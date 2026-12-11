import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AssetDetail } from "@/components/style/asset-detail";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";
import type { StyleAssetDetail } from "@/lib/types";

const detail: StyleAssetDetail = {
  id: "a1",
  project_id: "p",
  source_id: "s1",
  name: "冷峻",
  kind: "source",
  status: "active",
  current_version_id: "v2",
  created_at: "",
  updated_at: "",
  components: [],
  version: {
    id: "v2",
    asset_id: "a1",
    version: 2,
    stats_json: {
      char_count: 6000,
      sentence_mean: 18,
      sentence_stdev: 5,
      dialogue_ratio: 0.3,
      paragraph_mean: 60,
      lexical_diversity: 0.4,
      punctuation_ratios: {},
      top_4grams: [["雪落", 8]],
    },
    profile_json: {
      summary: "冷峻短句",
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
      name: "冷峻",
      source: "style_asset:a1@v2",
      summary: "冷峻短句",
      narrative_rules: ["动作先行"],
      style_examples: [],
      lexicon: [],
      anti_patterns: [],
      banned_phrases: [],
      dialogue_ratio: [0.2, 0.4],
      sentence_length: [13, 23],
      target_words: null,
      extra_rules: [],
    },
    snippets_json: [{ text: "甲推门。", source_id: "s1", anonymized: true }],
    confidence: "high",
    note: "自动分析",
    created_at: "2026-12-10T00:00:00",
  },
};

describe("AssetDetail", () => {
  it("shows stats and archives the asset", async () => {
    vi.spyOn(api, "listStyleAssetVersions").mockResolvedValue([detail.version!]);
    const update = vi.spyOn(api, "updateStyleAsset").mockResolvedValue(detail);
    renderWithQuery(<AssetDetail detail={detail} onChanged={() => undefined} />);

    expect(screen.getByText("平均句长")).toBeInTheDocument();
    expect(screen.getByText("18")).toBeInTheDocument();
    expect(screen.getByText("高频四字串：雪落")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "归档资产" }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith("a1", {
        base_version: 2,
        status: "archived",
      }),
    );
  });
});
