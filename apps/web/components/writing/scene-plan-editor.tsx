"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { Scene, SceneInput } from "@/lib/types";

export function ScenePlanEditor({
  chapterId,
  scenes,
  onSaved,
}: {
  chapterId: string;
  scenes: Scene[];
  onSaved: () => void;
}) {
  const [items, setItems] = useState<SceneInput[]>(
    scenes.map((scene) => ({
      title: scene.title,
      goal: scene.goal,
      conflict: scene.conflict,
      turn: scene.turn,
      pov_entity_id: scene.pov_entity_id,
      pov_name: scene.pov_name,
      location_id: scene.location_id,
      location_name: scene.location_name,
      beats: scene.beats_json,
      estimated_words: scene.estimated_words,
    })),
  );
  const save = useMutation({
    mutationFn: () => api.savePlan(chapterId, items),
    onSuccess: onSaved,
  });

  function update(index: number, key: keyof SceneInput, value: string) {
    setItems((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [key]: value } : item,
      ),
    );
  }

  function updateBeats(index: number, value: string) {
    setItems((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index
          ? {
              ...item,
              beats: value
                .split("\n")
                .map((line) => line.trim())
                .filter(Boolean),
            }
          : item,
      ),
    );
  }

  function move(index: number, delta: number) {
    setItems((current) => {
      const target = index + delta;
      if (target < 0 || target >= current.length) {
        return current;
      }
      const next = [...current];
      const [item] = next.splice(index, 1);
      next.splice(target, 0, item);
      return next;
    });
  }

  return (
    <Card>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-serif text-base">细纲</h2>
        <div className="flex gap-2">
          <Button
            variant="ghost"
            onClick={() =>
              setItems((current) => [...current, { title: "新场景", beats: [] }])
            }
          >
            增加场景
          </Button>
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            保存细纲
          </Button>
        </div>
      </div>
      {save.error ? (
        <p className="mb-2 text-xs text-red-700">{save.error.message}</p>
      ) : null}
      <div className="space-y-3">
        {items.map((scene, index) => (
          <div key={index} className="rounded border border-line p-3">
            <div className="grid gap-2 md:grid-cols-2">
              <div>
                <Label>场景标题</Label>
                <Input
                  value={scene.title}
                  onChange={(event) => update(index, "title", event.target.value)}
                />
              </div>
              <div>
                <Label>场景目标</Label>
                <Input
                  aria-label="场景目标"
                  value={scene.goal ?? ""}
                  onChange={(event) => update(index, "goal", event.target.value)}
                />
              </div>
              <div>
                <Label>冲突</Label>
                <Input
                  value={scene.conflict ?? ""}
                  onChange={(event) => update(index, "conflict", event.target.value)}
                />
              </div>
              <div>
                <Label>转折</Label>
                <Input
                  value={scene.turn ?? ""}
                  onChange={(event) => update(index, "turn", event.target.value)}
                />
              </div>
              <div>
                <Label>POV</Label>
                <Input
                  value={scene.pov_name ?? ""}
                  onChange={(event) => update(index, "pov_name", event.target.value)}
                />
              </div>
              <div>
                <Label>地点</Label>
                <Input
                  value={scene.location_name ?? ""}
                  onChange={(event) =>
                    update(index, "location_name", event.target.value)
                  }
                />
              </div>
            </div>
            <div className="mt-2">
              <Label>节拍（每行一个）</Label>
              <Textarea
                rows={3}
                value={(scene.beats ?? []).join("\n")}
                onChange={(event) => updateBeats(index, event.target.value)}
              />
            </div>
            <div className="mt-2 flex justify-end gap-2">
              <Button
                variant="ghost"
                onClick={() => move(index, -1)}
                disabled={index === 0}
              >
                上移
              </Button>
              <Button
                variant="ghost"
                onClick={() => move(index, 1)}
                disabled={index === items.length - 1}
              >
                下移
              </Button>
              <Button
                variant="danger"
                onClick={() =>
                  setItems((current) =>
                    current.filter((_, itemIndex) => itemIndex !== index),
                  )
                }
              >
                删除场景
              </Button>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
