from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.patch import PatchItemProposal


class StyleGuide(BaseModel):
    name: str = ""
    source: str = "manual"
    target_words: int | None = Field(default=None, ge=800, le=12000)
    banned_phrases: list[str] = Field(default_factory=list)
    dialogue_ratio: tuple[float, float] = (0.15, 0.6)
    sentence_length: tuple[float, float] = (10.0, 35.0)
    extra_rules: list[str] = Field(default_factory=list)
    summary: str = ""
    narrative_rules: list[str] = Field(default_factory=list)
    style_examples: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list)

    @field_validator("dialogue_ratio", "sentence_length")
    @classmethod
    def check_range(cls, value: tuple[float, float]) -> tuple[float, float]:
        if value[0] > value[1]:
            raise ValueError("区间下界不能大于上界")
        return value


class ChapterPlanScene(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str = ""
    conflict: str = ""
    turn: str = ""
    pov: str = ""
    location: str = ""
    beats: list[str] = Field(default_factory=list)
    estimated_words: int = Field(default=600, ge=100, le=5000)


class ChapterPlan(BaseModel):
    title: str = ""
    summary: str = ""
    scenes: list[ChapterPlanScene] = Field(min_length=3, max_length=6)


class ReviewIssue(BaseModel):
    severity: Literal["blocker", "major", "minor"]
    category: str
    quote: str
    suggestion: str
    dimension: str = ""


class ReviewReport(BaseModel):
    score: float = Field(ge=1, le=5)
    dimensions: dict[str, float] = Field(default_factory=dict)
    issues: list[ReviewIssue] = Field(default_factory=list)
    revision_brief: str = ""


class ContinuityIssue(BaseModel):
    severity: Literal["blocker", "major", "minor"]
    fact: str
    quote: str
    suggestion: str


class ContinuityReport(BaseModel):
    ok: bool
    issues: list[ContinuityIssue] = Field(default_factory=list)


class LintIssue(BaseModel):
    level: Literal["info", "warn", "fail"]
    code: str
    message: str
    samples: list[str] = Field(default_factory=list)


class LintReport(BaseModel):
    issues: list[LintIssue] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)

    @property
    def has_fail(self) -> bool:
        return any(issue.level == "fail" for issue in self.issues)


class CuratorOutput(BaseModel):
    summary: str = ""
    items: list[PatchItemProposal] = Field(default_factory=list)
