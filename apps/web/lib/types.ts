export interface Project {
  id: string;
  title: string;
  genre: string;
  target_words: number | null;
  theme: string;
  tone: string;
  pov: string;
  synopsis: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  title: string;
  genre?: string;
  target_words?: number | null;
  theme?: string;
  tone?: string;
  pov?: string;
  synopsis?: string;
}

export type EntityType =
  | "character"
  | "location"
  | "faction"
  | "item"
  | "rule"
  | "concept";

export type EntityStatus = "draft" | "confirmed";

export interface Entity {
  id: string;
  project_id: string;
  type: EntityType;
  name: string;
  aliases_json: string[];
  summary: string;
  attributes_json: Record<string, unknown>;
  status: EntityStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface EntityInput {
  type: EntityType;
  name: string;
  aliases_json?: string[];
  summary?: string;
  attributes_json?: Record<string, unknown>;
  status?: EntityStatus;
}

export interface Relation {
  id: string;
  project_id: string;
  source_id: string;
  target_id: string;
  type: string;
  label: string;
  description: string;
  attributes_json: Record<string, unknown>;
  directed: boolean;
  strength: number;
  status: EntityStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface RelationInput {
  source_id: string;
  target_id: string;
  type: string;
  label?: string;
  description?: string;
  attributes_json?: Record<string, unknown>;
  directed?: boolean;
  strength?: number;
  status?: EntityStatus;
}

export type TimePrecision = "year" | "month" | "day" | "fuzzy" | "unknown";
export type ParticipantRole = "protagonist" | "participant" | "witness";

export interface EventParticipant {
  entity_id: string;
  role: ParticipantRole;
  note: string;
}

export interface Event {
  id: string;
  project_id: string;
  title: string;
  summary: string;
  time_label: string;
  time_sort_start: number | null;
  time_sort_end: number | null;
  time_precision: TimePrecision;
  narrative_order: number;
  location_id: string | null;
  outline_node_id: string | null;
  importance: number;
  status: EntityStatus;
  version: number;
  participants: EventParticipant[];
  created_at: string;
  updated_at: string;
}

export interface EventInput {
  title: string;
  summary?: string;
  time_label?: string;
  time_sort_start?: number | null;
  time_sort_end?: number | null;
  time_precision?: TimePrecision;
  narrative_order?: number | null;
  location_id?: string | null;
  outline_node_id?: string | null;
  importance?: number;
  status?: EntityStatus;
  participants?: EventParticipant[];
}

export type OutlineKind = "act" | "volume" | "chapter" | "scene";
export type OutlineStatus = "planned" | "drafting" | "done" | "cut";

export interface OutlineNode {
  id: string;
  project_id: string;
  parent_id: string | null;
  kind: OutlineKind;
  title: string;
  summary: string;
  order_index: number;
  status: OutlineStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface OutlineNodeInput {
  parent_id?: string | null;
  kind: OutlineKind;
  title: string;
  summary?: string;
  order_index?: number | null;
  status?: OutlineStatus;
}

export interface CompletenessSection {
  key: string;
  label: string;
  score: number;
  done: boolean;
}

export interface Completeness {
  overall: number;
  sections: CompletenessSection[];
}

export interface Bible {
  project: Project;
  entities: Entity[];
  relations: Relation[];
  events: Event[];
  outline: OutlineNode[];
  completeness: Completeness;
}

export type GraphView = "timeline" | "world" | "map";

export interface GraphNode {
  id: string;
  kind: string;
  label: string;
  x: number;
  y: number;
  data: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  label: string;
  directed: boolean;
  strength: number;
  data: Record<string, unknown>;
}

export interface GraphMeta {
  node_count: number;
  edge_count: number;
  over_limit: boolean;
  layout_saved: boolean;
}

export interface GraphResponse {
  view: GraphView;
  nodes: GraphNode[];
  edges: GraphEdge[];
  meta: GraphMeta;
}

export interface GraphQuery {
  view: GraphView;
  sort?: "story" | "narrative";
  entity_type?: EntityType;
  relation_type?: string;
  status?: EntityStatus;
  character_id?: string;
  location_id?: string;
  volume_id?: string;
  min_importance?: number;
}

export interface LayoutItem {
  node_id: string;
  x: number;
  y: number;
}

export type PatchOp = "create" | "update" | "delete";
export type PatchKind = "entity" | "relation" | "event" | "outline_node";
export type PatchItemStatus = "pending" | "accepted" | "rejected" | "failed";
export type PatchStatus = "pending" | "accepted" | "rejected" | "partial";

export interface PatchItem {
  id: string;
  patch_id: string;
  op: PatchOp;
  kind: PatchKind;
  target_id: string | null;
  base_version: number | null;
  payload_json: Record<string, unknown>;
  before_json: Record<string, unknown> | null;
  status: PatchItemStatus;
  error: string | null;
}

export interface Patch {
  id: string;
  project_id: string;
  session_id: string | null;
  message_id: string | null;
  source?: "chat" | "writing";
  run_id?: string | null;
  summary: string;
  status: PatchStatus;
  resolved_at: string | null;
  items: PatchItem[];
  created_at: string;
  updated_at: string;
}

export type ChatMode = "guided" | "free";
export type MessageRole = "user" | "assistant" | "tool";

export interface ChatSession {
  id: string;
  project_id: string;
  mode: ChatMode;
  current_step: string;
  title: string;
  archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: MessageRole;
  content: string;
  tool_calls_json: unknown[] | null;
  patch_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionDetail extends ChatSession {
  messages: ChatMessage[];
  pending_patch: Patch | null;
}

export interface StreamEvent {
  event:
    | "message_delta"
    | "tool_start"
    | "tool_result"
    | "patch_created"
    | "error"
    | "done";
  data: Record<string, unknown>;
}

export interface ExportResult {
  format: "markdown" | "json";
  path: string;
  bytes: number;
}

export interface ExportFile {
  name: string;
  bytes: number;
  modified_at: string;
}

export type ChapterStatus = "planned" | "drafting" | "drafted" | "approved";

export interface Chapter {
  id: string;
  project_id: string;
  outline_node_id: string;
  title: string;
  summary: string;
  status: ChapterStatus;
  target_words: number | null;
  style_guide_json: Record<string, unknown>;
  approved_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Scene {
  id: string;
  chapter_id: string;
  order_index: number;
  title: string;
  goal: string;
  conflict: string;
  turn: string;
  pov_entity_id: string | null;
  pov_name: string;
  location_id: string | null;
  location_name: string;
  beats_json: string[];
  estimated_words: number | null;
}

export interface SceneInput {
  title: string;
  goal?: string;
  conflict?: string;
  turn?: string;
  pov_entity_id?: string | null;
  pov_name?: string;
  location_id?: string | null;
  location_name?: string;
  beats?: string[];
  estimated_words?: number | null;
}

export interface ChapterVersionSummary {
  id: string;
  chapter_id: string;
  version: number;
  word_count: number;
  status: "draft" | "approved" | "superseded";
  created_at: string;
}

export interface ChapterVersionDetail extends ChapterVersionSummary {
  content: string;
  plan_json: Record<string, unknown>;
  review_json: Record<string, unknown>;
  metrics_json: Record<string, unknown>;
}

export interface ChapterDetail {
  chapter: Chapter;
  scenes: Scene[];
  versions: ChapterVersionSummary[];
  active_run_id: string | null;
  latest_patch: Patch | null;
}

export interface GenerationRun {
  id: string;
  project_id: string;
  chapter_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
  stage: string;
  progress: number;
  instructions: string;
  config_json: Record<string, unknown>;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface GenerationStep {
  seq: number;
  stage: string;
  agent: string;
  status: string;
  summary: string;
  error: string | null;
}

export interface RunDetail extends GenerationRun {
  steps: GenerationStep[];
  patch: Patch | null;
}

export interface WritingStreamEvent {
  event: string;
  data: Record<string, unknown>;
}

export interface StyleSource {
  id: string;
  project_id: string;
  title: string;
  source_type: "upload" | "project_chapters" | "public_domain" | "builtin";
  license_note: string;
  char_count: number;
  status: "imported" | "analyzing" | "ready" | "failed";
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface StyleSnippet {
  text: string;
  source_id: string;
  anonymized: boolean;
}

export interface StyleStats {
  char_count: number;
  sentence_mean: number;
  sentence_stdev: number;
  dialogue_ratio: number;
  paragraph_mean: number;
  lexical_diversity: number;
  punctuation_ratios: Record<string, number>;
  top_4grams: Array<[string, number]>;
}

export interface StyleProfile {
  summary: string;
  narrative_distance: string;
  diction: string;
  syntax: string;
  dialogue: string;
  imagery: string;
  pacing: string;
  rules_do: string[];
  rules_dont: string[];
  lexicon: string[];
  banned_phrases: string[];
  confidence: string;
}

export interface StyleAssetVersion {
  id: string;
  asset_id: string;
  version: number;
  stats_json: StyleStats;
  profile_json: StyleProfile;
  style_guide_json: StyleGuidePayload;
  snippets_json: StyleSnippet[];
  confidence: string;
  note: string;
  created_at: string;
}

export interface StyleAsset {
  id: string;
  project_id: string;
  source_id: string | null;
  name: string;
  kind: "source" | "blend" | "imported";
  status: "draft" | "active" | "archived";
  current_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface StyleAssetDetail extends StyleAsset {
  version: StyleAssetVersion | null;
  components: Array<{ asset_id: string; weight: number }>;
}

export interface StyleGuidePayload {
  name: string;
  source: string;
  summary: string;
  narrative_rules: string[];
  style_examples: string[];
  lexicon: string[];
  anti_patterns: string[];
  banned_phrases: string[];
  dialogue_ratio: [number, number];
  sentence_length: [number, number];
  target_words: number | null;
  extra_rules: string[];
}

export interface StyleJob {
  id: string;
  project_id: string;
  kind: "analyze" | "evaluate";
  subject_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
  stage: string;
  progress: number;
  config_json: Record<string, unknown>;
  error_code: string | null;
  error_message: string | null;
}

export interface StyleJobDetail extends StyleJob {
  steps: Array<{
    seq: number;
    stage: string;
    status: string;
    summary: string;
    error: string | null;
  }>;
}

export interface StyleEvaluation {
  id: string;
  asset_id: string;
  prompt: string;
  variant_a_text: string;
  variant_b_text: string;
  metrics_json: Record<string, unknown>;
  preference: "a" | "b" | "tie" | null;
  revealed: boolean;
  mapping: Record<string, string> | null;
  created_at: string;
}

export interface LLMConfig {
  provider: string;
  provider_label: string;
  base_url: string;
  model: string;
  available_models: string[];
  api_key_configured: boolean;
  api_key_hint: string;
  api_key_source: string;
}

export interface LLMConfigUpdate {
  provider: "deepseek";
  api_key?: string;
  model?: string;
}

export interface ExtractedEntity {
  type: EntityType;
  name: string;
  aliases: string[];
  summary: string;
  attributes: Record<string, unknown>;
}

export interface ExtractedRelation {
  source: string;
  target: string;
  type: string;
  label: string;
  description: string;
  directed: boolean;
  strength: number;
}

export interface BibleExtraction {
  title: string;
  genre: string;
  theme: string;
  tone: string;
  pov: string;
  synopsis: string;
  entities: ExtractedEntity[];
  relations: ExtractedRelation[];
}

export interface ProjectExtractionPreview extends BibleExtraction {
  skipped_entities: number;
  skipped_relations: number;
}

export interface ExtractionMergeResult {
  project_id: string;
  added_entities: number;
  added_relations: number;
  skipped_entities: number;
  skipped_relations: number;
  updated_fields: string[];
}
