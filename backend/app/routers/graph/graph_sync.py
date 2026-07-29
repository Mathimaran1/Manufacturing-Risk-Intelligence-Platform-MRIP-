# ==============================================================================
# MRIP - Graph Sync Router
# Purpose: Trigger and verify the PostgreSQL → Neo4j entity synchronisation.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException

from app.schemas.graph import GraphCountsResponse, GraphSyncResponse
from app.services.auth import get_current_user
from app.services.graph import get_graph_counts, sync_all

router = APIRouter()


@router.post("/sync", response_model=GraphSyncResponse)
def run_graph_sync(_=Depends(get_current_user)):
    """
    Rebuild the Neo4j Supply Chain Graph from PostgreSQL.

    Idempotent: nodes and relationships are MERGEd on their keys, so
    repeated calls converge on the same graph. Expensive — it reads every
    catalog, supplier and order row.

    When Neo4j is unavailable the response carries available=false and
    success=false rather than an error, so callers can degrade gracefully.
    """
    result = sync_all()

    # Neo4j being switched off or unreachable is a degraded state, not a failure.
    if result["available"] and not result["success"]:
        raise HTTPException(status_code=500, detail=result["detail"])

    return result


@router.get("/counts", response_model=GraphCountsResponse)
def read_graph_counts(_=Depends(get_current_user)):
    """Current node counts by label and relationship counts by type."""
    result = get_graph_counts()

    if result["available"] and not result["success"]:
        raise HTTPException(status_code=500, detail=result["detail"])

    return result
