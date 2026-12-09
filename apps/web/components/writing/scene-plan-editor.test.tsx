import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ScenePlanEditor } from "@/components/writing/scene-plan-editor";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("ScenePlanEditor", () => {
  it("saves edited scene goal", async () => {
    const save = vi.spyOn(api, "savePlan").mockResolvedValue([]);
    renderWithQuery(
      <ScenePlanEditor
        chapterId="c1"
        scenes={[
          {
            id: "s1",
            chapter_id: "c1",
            order_index: 1,
            title: "客栈试探",
            goal: "旧目标",
            conflict: "",
            turn: "",
            pov_entity_id: null,
            pov_name: "沈砚",
            location_id: null,
            location_name: "客栈",
            beats_json: [],
            estimated_words: 900,
          },
        ]}
        onSaved={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("场景目标"), {
      target: { value: "新目标" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存细纲" }));
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0][1][0].goal).toBe("新目标");
  });
});
