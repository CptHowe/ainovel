import type {
  Bible,
  BibleExtraction,
  Chapter,
  ChapterDetail,
  ChapterVersionDetail,
  ChapterVersionSummary,
  ChatSession,
  Entity,
  EntityInput,
  Event,
  EventInput,
  ExportFile,
  ExportResult,
  ExtractionMergeResult,
  GenerationRun,
  GraphQuery,
  GraphResponse,
  LayoutItem,
  LLMConfig,
  LLMConfigUpdate,
  OutlineNode,
  OutlineNodeInput,
  Patch,
  Project,
  ProjectCreate,
  ProjectExtractionPreview,
  Relation,
  RelationInput,
  RunDetail,
  Scene,
  SceneInput,
  SessionDetail,
  StreamEvent,
  StyleAsset,
  StyleAssetDetail,
  StyleAssetVersion,
  StyleEvaluation,
  StyleGuidePayload,
  StyleJob,
  StyleJobDetail,
  StyleSource,
  StyleStats,
  WritingStreamEvent,
} from "@/lib/types";

export class ApiError extends Error {
  status: number;
  code: string;
  detail: unknown;

  constructor(status: number, body: unknown) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? (body as { detail: unknown }).detail
        : null;
    const message =
      detail && typeof detail === "object" && "message" in detail
        ? String((detail as { message: unknown }).message)
        : `请求失败 (${status})`;
    super(message);
    this.status = status;
    this.detail = detail;
    this.code =
      detail && typeof detail === "object" && "code" in detail
        ? String((detail as { code: unknown }).code)
        : "http_error";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jsonBody(method: string, body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

export function parseSSEBlock(block: string): StreamEvent | null {
  let event: StreamEvent["event"] = "message_delta";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim() as StreamEvent["event"];
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (dataLines.length === 0) {
    return null;
  }
  return { event, data: JSON.parse(dataLines.join("\n")) as Record<string, unknown> };
}

export async function streamChat(
  projectId: string,
  sessionId: string,
  content: string,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const response = await fetch(
    `/api/projects/${projectId}/chat/sessions/${sessionId}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    },
  );
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) {
        continue;
      }
      const parsed = parseSSEBlock(block);
      if (parsed) {
        onEvent(parsed);
      }
    }
  }
  if (buffer.trim()) {
    const parsed = parseSSEBlock(buffer);
    if (parsed) {
      onEvent(parsed);
    }
  }
}

export function parseWritingSSEBlock(block: string): WritingStreamEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      data.push(line.slice(5).trimStart());
    }
  }
  if (data.length === 0) {
    return null;
  }
  return { event, data: JSON.parse(data.join("\n")) as Record<string, unknown> };
}

export async function streamRunEvents(
  runId: string,
  onEvent: (event: WritingStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/runs/${runId}/events`, { cache: "no-store", signal });
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) {
        continue;
      }
      const parsed = parseWritingSSEBlock(block);
      if (parsed) {
        onEvent(parsed);
      }
    }
  }
  if (buffer.trim()) {
    const parsed = parseWritingSSEBlock(buffer);
    if (parsed) {
      onEvent(parsed);
    }
  }
}

export async function streamStyleJobEvents(
  jobId: string,
  onEvent: (event: { event: string; data: Record<string, unknown> }) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/style/jobs/${jobId}/events`, { cache: "no-store", signal });
  if (!response.ok || !response.body) throw new ApiError(response.status, null);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) continue;
      const parsed = parseWritingSSEBlock(block);
      if (parsed) onEvent(parsed);
    }
  }
}

export const api = {
  getLlmConfig: () => request<LLMConfig>("/api/settings/llm"),
  updateLlmConfig: (input: LLMConfigUpdate) =>
    request<LLMConfig>("/api/settings/llm", jsonBody("PUT", input)),

  extractBible: (text: string) =>
    request<BibleExtraction>("/api/projects/extract", jsonBody("POST", { text })),
  createProjectFromExtraction: (extraction: BibleExtraction) =>
    request<Project>("/api/projects/extract/commit", jsonBody("POST", extraction)),
  extractProjectBible: (projectId: string, text: string) =>
    request<ProjectExtractionPreview>(
      `/api/projects/${projectId}/extract`,
      jsonBody("POST", { text }),
    ),
  mergeProjectExtraction: (projectId: string, extraction: BibleExtraction) =>
    request<ExtractionMergeResult>(
      `/api/projects/${projectId}/extract/commit`,
      jsonBody("POST", extraction),
    ),

  listProjects: () => request<Project[]>("/api/projects"),
  createProject: (input: ProjectCreate) =>
    request<Project>("/api/projects", jsonBody("POST", input)),
  getProject: (projectId: string) => request<Project>(`/api/projects/${projectId}`),
  updateProject: (projectId: string, patch: Partial<ProjectCreate>) =>
    request<Project>(`/api/projects/${projectId}`, jsonBody("PATCH", patch)),
  deleteProject: (projectId: string) =>
    request<void>(`/api/projects/${projectId}`, { method: "DELETE" }),

  getBible: (projectId: string) =>
    request<Bible>(`/api/projects/${projectId}/bible`),

  createEntity: (projectId: string, input: EntityInput) =>
    request<Entity>(`/api/projects/${projectId}/entities`, jsonBody("POST", input)),
  updateEntity: (
    projectId: string,
    entityId: string,
    patch: Partial<EntityInput> & { version: number },
  ) =>
    request<Entity>(
      `/api/projects/${projectId}/entities/${entityId}`,
      jsonBody("PATCH", patch),
    ),
  deleteEntity: (projectId: string, entityId: string) =>
    request<void>(`/api/projects/${projectId}/entities/${entityId}`, {
      method: "DELETE",
    }),

  createRelation: (projectId: string, input: RelationInput) =>
    request<Relation>(`/api/projects/${projectId}/relations`, jsonBody("POST", input)),
  updateRelation: (
    projectId: string,
    relationId: string,
    patch: Partial<RelationInput> & { version: number },
  ) =>
    request<Relation>(
      `/api/projects/${projectId}/relations/${relationId}`,
      jsonBody("PATCH", patch),
    ),
  deleteRelation: (projectId: string, relationId: string) =>
    request<void>(`/api/projects/${projectId}/relations/${relationId}`, {
      method: "DELETE",
    }),

  createEvent: (projectId: string, input: EventInput) =>
    request<Event>(`/api/projects/${projectId}/events`, jsonBody("POST", input)),
  updateEvent: (
    projectId: string,
    eventId: string,
    patch: Partial<EventInput> & { version: number },
  ) =>
    request<Event>(
      `/api/projects/${projectId}/events/${eventId}`,
      jsonBody("PATCH", patch),
    ),
  deleteEvent: (projectId: string, eventId: string) =>
    request<void>(`/api/projects/${projectId}/events/${eventId}`, {
      method: "DELETE",
    }),

  createOutlineNode: (projectId: string, input: OutlineNodeInput) =>
    request<OutlineNode>(
      `/api/projects/${projectId}/outline`,
      jsonBody("POST", input),
    ),
  updateOutlineNode: (
    projectId: string,
    nodeId: string,
    patch: Partial<OutlineNodeInput> & { version: number },
  ) =>
    request<OutlineNode>(
      `/api/projects/${projectId}/outline/${nodeId}`,
      jsonBody("PATCH", patch),
    ),
  deleteOutlineNode: (projectId: string, nodeId: string) =>
    request<void>(`/api/projects/${projectId}/outline/${nodeId}`, {
      method: "DELETE",
    }),

  getGraph: (projectId: string, query: GraphQuery) => {
    const params = new URLSearchParams({ view: query.view });
    for (const [key, value] of Object.entries(query)) {
      if (key !== "view" && value !== undefined && value !== null && value !== "") {
        params.set(key, String(value));
      }
    }
    return request<GraphResponse>(`/api/projects/${projectId}/graph?${params.toString()}`);
  },
  saveLayout: (projectId: string, view: string, items: LayoutItem[]) =>
    request<{ saved: number }>(
      `/api/projects/${projectId}/graph/layout`,
      jsonBody("PUT", { view, items }),
    ),

  listSessions: (projectId: string, includeArchived = false) =>
    request<ChatSession[]>(
      `/api/projects/${projectId}/chat/sessions${
        includeArchived ? "?include_archived=true" : ""
      }`,
    ),
  createSession: (projectId: string, mode: "guided" | "free") =>
    request<ChatSession>(
      `/api/projects/${projectId}/chat/sessions`,
      jsonBody("POST", { mode, title: mode === "guided" ? "引导式对话" : "自由对话" }),
    ),
  getSession: (projectId: string, sessionId: string) =>
    request<SessionDetail>(`/api/projects/${projectId}/chat/sessions/${sessionId}`),
  updateSession: (projectId: string, sessionId: string, patch: Record<string, unknown>) =>
    request<ChatSession>(
      `/api/projects/${projectId}/chat/sessions/${sessionId}`,
      jsonBody("PATCH", patch),
    ),
  deleteSession: (projectId: string, sessionId: string) =>
    request<void>(`/api/projects/${projectId}/chat/sessions/${sessionId}`, {
      method: "DELETE",
    }),

  acceptPatch: (patchId: string, itemIds: string[]) =>
    request<Patch>(`/api/patches/${patchId}/accept`, jsonBody("POST", { item_ids: itemIds })),
  rejectPatch: (patchId: string, itemIds: string[]) =>
    request<Patch>(`/api/patches/${patchId}/reject`, jsonBody("POST", { item_ids: itemIds })),

  listChapters: (projectId: string) =>
    request<Chapter[]>(`/api/projects/${projectId}/chapters`),
  createChapter: (projectId: string, outlineNodeId: string, targetWords?: number) =>
    request<Chapter>(
      `/api/projects/${projectId}/chapters`,
      jsonBody("POST", {
        outline_node_id: outlineNodeId,
        target_words: targetWords ?? null,
      }),
    ),
  getChapter: (chapterId: string) =>
    request<ChapterDetail>(`/api/chapters/${chapterId}`),
  updateChapter: (chapterId: string, patch: Record<string, unknown>) =>
    request<Chapter>(`/api/chapters/${chapterId}`, jsonBody("PATCH", patch)),
  savePlan: (chapterId: string, scenes: SceneInput[]) =>
    request<Scene[]>(`/api/chapters/${chapterId}/plan`, jsonBody("PUT", { scenes })),
  deleteChapter: (chapterId: string) =>
    request<void>(`/api/chapters/${chapterId}`, { method: "DELETE" }),

  createRun: (chapterId: string, input: Record<string, unknown>) =>
    request<GenerationRun>(`/api/chapters/${chapterId}/runs`, jsonBody("POST", input)),
  getRun: (runId: string) => request<RunDetail>(`/api/runs/${runId}`),
  cancelRun: (runId: string) =>
    request<GenerationRun>(`/api/runs/${runId}/cancel`, { method: "POST" }),
  retryRun: (runId: string) =>
    request<GenerationRun>(`/api/runs/${runId}/retry`, { method: "POST" }),

  listVersions: (chapterId: string) =>
    request<ChapterVersionSummary[]>(`/api/chapters/${chapterId}/versions`),
  getVersion: (versionId: string) =>
    request<ChapterVersionDetail>(`/api/versions/${versionId}`),
  updateVersion: (versionId: string, content: string) =>
    request<ChapterVersionDetail>(
      `/api/versions/${versionId}`,
      jsonBody("PATCH", { content }),
    ),
  approveVersion: (versionId: string, acknowledgeWarnings = false) =>
    request<{
      version: ChapterVersionDetail;
      chapter_status: string;
      warnings: string[];
    }>(
      `/api/versions/${versionId}/approve`,
      jsonBody("POST", { acknowledge_warnings: acknowledgeWarnings }),
    ),

  exportProject: (projectId: string, format: "markdown" | "json") =>
    request<ExportResult>(
      `/api/projects/${projectId}/export`,
      jsonBody("POST", { format }),
    ),
  listExportFiles: (projectId: string) =>
    request<ExportFile[]>(`/api/projects/${projectId}/export/files`),
  deleteExportFile: (projectId: string, filename: string) =>
    request<void>(
      `/api/projects/${projectId}/export/files/${encodeURIComponent(filename)}`,
      { method: "DELETE" },
    ),

  listStyleSources: (projectId: string) =>
    request<StyleSource[]>(`/api/projects/${projectId}/style/sources`),
  createStyleSource: (projectId: string, input: Record<string, unknown>) =>
    request<StyleSource>(`/api/projects/${projectId}/style/sources`, jsonBody("POST", input)),
  deleteStyleSource: (sourceId: string) =>
    request<void>(`/api/style/sources/${sourceId}`, { method: "DELETE" }),
  analyzeStyleSource: (sourceId: string) =>
    request<StyleJob>(`/api/style/sources/${sourceId}/analyze`, { method: "POST" }),
  getStyleJob: (jobId: string) => request<StyleJobDetail>(`/api/style/jobs/${jobId}`),

  listStyleAssets: (projectId: string) =>
    request<StyleAsset[]>(`/api/projects/${projectId}/style/assets`),
  getStyleAsset: (assetId: string) =>
    request<StyleAssetDetail>(`/api/style/assets/${assetId}`),
  listStyleAssetVersions: (assetId: string) =>
    request<StyleAssetVersion[]>(`/api/style/assets/${assetId}/versions`),
  updateStyleAsset: (assetId: string, patch: Record<string, unknown>) =>
    request<StyleAssetDetail>(`/api/style/assets/${assetId}`, jsonBody("PATCH", patch)),
  deleteStyleAsset: (assetId: string) =>
    request<void>(`/api/style/assets/${assetId}`, { method: "DELETE" }),
  blendStyleAssets: (projectId: string, input: Record<string, unknown>) =>
    request<StyleAsset>(`/api/projects/${projectId}/style/assets/blend`, jsonBody("POST", input)),
  exportStyleGuide: (assetId: string) =>
    request<StyleGuidePayload>(`/api/style/assets/${assetId}/style-guide`),
  importStyleGuide: (projectId: string, input: Record<string, unknown>) =>
    request<StyleAsset>(`/api/projects/${projectId}/style/assets/import`, jsonBody("POST", input)),
  evaluateStyleAsset: (assetId: string, prompt: string, targetWords = 800) =>
    request<StyleEvaluation>(`/api/style/assets/${assetId}/evaluations`, jsonBody("POST", { prompt, target_words: targetWords })),
  listStyleEvaluations: (assetId: string) =>
    request<StyleEvaluation[]>(`/api/style/assets/${assetId}/evaluations`),
  getStyleEvaluation: (evaluationId: string) =>
    request<StyleEvaluation>(`/api/style/evaluations/${evaluationId}`),
  chooseStyleEvaluation: (evaluationId: string, preference: "a" | "b" | "tie") =>
    request<StyleEvaluation>(`/api/style/evaluations/${evaluationId}/choose`, jsonBody("POST", { preference })),
};
