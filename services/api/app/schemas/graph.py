from typing import Any, Literal

from pydantic import BaseModel, Field

GraphView = Literal["timeline", "world", "map"]


class GraphNode(BaseModel):
    id: str
    kind: str
    label: str
    x: float
    y: float
    data: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    label: str = ""
    directed: bool = False
    strength: int = 3
    data: dict[str, Any] = Field(default_factory=dict)


class GraphMeta(BaseModel):
    node_count: int
    edge_count: int
    over_limit: bool
    layout_saved: bool


class GraphOut(BaseModel):
    view: GraphView
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    meta: GraphMeta


class LayoutItem(BaseModel):
    node_id: str
    x: float
    y: float


class LayoutIn(BaseModel):
    view: GraphView
    items: list[LayoutItem] = Field(default_factory=list)


class LayoutOut(BaseModel):
    saved: int
