from pydantic import BaseModel
from typing import Dict, List


class GraphWriteStat(BaseModel):
    rows: int
    created: int
    properties_set: int


class GraphConstraintSummary(BaseModel):
    created: List[str] = []
    existing: List[str] = []


class GraphSyncResponse(BaseModel):
    available: bool
    success: bool
    detail: str
    constraints: GraphConstraintSummary = GraphConstraintSummary()
    nodes: Dict[str, GraphWriteStat] = {}
    relationships: Dict[str, GraphWriteStat] = {}
    node_counts: Dict[str, int] = {}
    relationship_counts: Dict[str, int] = {}
    total_nodes: int = 0
    total_relationships: int = 0
    duration_seconds: float = 0.0


class GraphCountsResponse(BaseModel):
    available: bool
    success: bool
    detail: str
    node_counts: Dict[str, int] = {}
    relationship_counts: Dict[str, int] = {}
    total_nodes: int = 0
    total_relationships: int = 0
