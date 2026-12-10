from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceType = Literal["upload", "project_chapters", "public_domain", "builtin"]
AssetKind = Literal["source", "blend", "imported"]
JobKind = Literal["analyze", "evaluate"]


class SourceCreate(BaseModel):
    title: str = ""
    source_type: SourceType
    content: str | None = None
    chapter_ids: list[str] | None = None
    example_id: str | None = None
    license_note: str = ""
    rights_confirmed: bool = False

    @model_validator(mode="after")
    def validate_shape(self) -> "SourceCreate":
        if self.source_type in ("upload", "public_domain") and not (self.content or "").strip():
            raise ValueError("缺少语料正文")
        if self.source_type == "project_chapters" and not self.chapter_ids:
            raise ValueError("缺少章节选择")
        if self.source_type == "builtin" and not self.example_id:
            raise ValueError("缺少内置示例 ID")
        return self


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    title: str
    source_type: str
    license_note: str
    char_count: int
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime


class SourceDetail(SourceOut):
    preview: str


class StyleStats(BaseModel):
    char_count: int = 0
    sentence_mean: float = 0.0
    sentence_stdev: float = 0.0
    dialogue_ratio: float = 0.0
    paragraph_mean: float = 0.0
    lexical_diversity: float = 0.0
    punctuation_ratios: dict[str, float] = Field(default_factory=dict)
    top_4grams: list[tuple[str, int]] = Field(default_factory=list)


class StyleObservation(BaseModel):
    narrative_distance: str = ""
    diction: str = ""
    syntax: str = ""
    dialogue: str = ""
    imagery: str = ""
    pacing: str = ""
    rules_do: list[str] = Field(default_factory=list)
    rules_dont: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    banned_phrases: list[str] = Field(default_factory=list)


class StyleProfile(StyleObservation):
    summary: str = ""
    confidence: str = "low"


class StyleSnippet(BaseModel):
    text: str
    source_id: str = ""
    anonymized: bool = True


class StyleGuidePayload(BaseModel):
    name: str = ""
    source: str = ""
    summary: str = ""
    narrative_rules: list[str] = Field(default_factory=list)
    style_examples: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list)
    banned_phrases: list[str] = Field(default_factory=list)
    dialogue_ratio: tuple[float, float] = (0.15, 0.6)
    sentence_length: tuple[float, float] = (10.0, 35.0)
    target_words: int | None = None
    extra_rules: list[str] = Field(default_factory=list)


class AssetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    version: int
    stats_json: dict
    profile_json: dict
    style_guide_json: dict
    snippets_json: list
    confidence: str
    note: str
    created_at: datetime


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    source_id: str | None
    name: str
    kind: str
    status: str
    current_version_id: str | None
    created_at: datetime
    updated_at: datetime


class AssetDetail(AssetOut):
    version: AssetVersionOut | None
    components: list[dict] = Field(default_factory=list)


class AssetPatch(BaseModel):
    base_version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["active", "archived"] | None = None
    summary: str | None = None
    narrative_rules: list[str] | None = None
    anti_patterns: list[str] | None = None
    banned_phrases: list[str] | None = None
    lexicon: list[str] | None = None
    snippet_indexes: list[int] | None = None
    note: str = ""


class BlendComponentIn(BaseModel):
    asset_id: str
    weight: float = Field(gt=0, le=1)


class BlendCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    components: list[BlendComponentIn] = Field(min_length=2, max_length=4)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    kind: str
    subject_id: str
    status: str
    stage: str
    progress: int
    config_json: dict
    result_json: dict | None = None
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class JobStepOut(BaseModel):
    seq: int
    stage: str
    status: str
    summary: str
    error: str | None


class JobDetail(JobOut):
    steps: list[JobStepOut] = Field(default_factory=list)


class EvaluationCreate(BaseModel):
    prompt: str = Field(min_length=10, max_length=2000)
    target_words: int = Field(default=800, ge=300, le=3000)


class EvaluationOut(BaseModel):
    id: str
    asset_id: str
    prompt: str
    variant_a_text: str
    variant_b_text: str
    metrics_json: dict
    preference: str | None
    revealed: bool
    mapping: dict | None = None
    created_at: datetime


class ChooseIn(BaseModel):
    preference: Literal["a", "b", "tie"]


class StyleGuideImport(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    style_guide: StyleGuidePayload
