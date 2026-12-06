"use client";

import { useState, type FormEvent } from "react";
import { z } from "zod";

import { Button, Input, Label, Textarea } from "@/components/ui";
import type { ProjectCreate } from "@/lib/types";

const schema = z.object({
  title: z.string().trim().min(1, "请输入书名").max(200, "书名过长"),
  genre: z.string().max(80, "题材过长"),
  target_words: z.number().int().min(0, "目标字数不能为负").nullable(),
});

export function ProjectForm({
  onSubmit,
  pending = false,
  error = null,
}: {
  onSubmit: (input: ProjectCreate) => void | Promise<void>;
  pending?: boolean;
  error?: string | null;
}) {
  const [title, setTitle] = useState("");
  const [genre, setGenre] = useState("");
  const [targetWords, setTargetWords] = useState("");
  const [synopsis, setSynopsis] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = schema.safeParse({
      title,
      genre,
      target_words: targetWords.trim() === "" ? null : Number(targetWords),
    });
    if (!parsed.success) {
      setFormError(parsed.error.issues[0]?.message ?? "表单不合法");
      return;
    }
    setFormError(null);
    await onSubmit({
      title: parsed.data.title,
      genre: parsed.data.genre,
      target_words: parsed.data.target_words,
      theme: "",
      tone: "",
      pov: "",
      synopsis,
    });
    setTitle("");
    setGenre("");
    setTargetWords("");
    setSynopsis("");
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3" data-testid="project-form">
      <div>
        <Label htmlFor="project-title">书名</Label>
        <Input
          id="project-title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="例如：长夜将明"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="project-genre">题材</Label>
          <Input
            id="project-genre"
            value={genre}
            onChange={(event) => setGenre(event.target.value)}
            placeholder="玄幻 / 都市 / 历史"
          />
        </div>
        <div>
          <Label htmlFor="project-words">目标字数</Label>
          <Input
            id="project-words"
            inputMode="numeric"
            value={targetWords}
            onChange={(event) => setTargetWords(event.target.value)}
            placeholder="300000"
          />
        </div>
      </div>
      <div>
        <Label htmlFor="project-synopsis">简介</Label>
        <Textarea
          id="project-synopsis"
          rows={3}
          value={synopsis}
          onChange={(event) => setSynopsis(event.target.value)}
          placeholder="一句话或一段话"
        />
      </div>
      {formError ? <p className="text-sm text-red-700">{formError}</p> : null}
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      <Button type="submit" disabled={pending}>
        {pending ? "创建中…" : "创建项目"}
      </Button>
    </form>
  );
}
