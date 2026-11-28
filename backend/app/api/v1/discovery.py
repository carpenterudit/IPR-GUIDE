"""M5 Prior Art Discovery and Source Retrieval API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.discovery import (
    DiscoverPriorArtRequest,
    InventionSourcesListResponse,
    SearchRunListResponse,
    SearchRunResponse,
    SourceDetailResponse,
    StandaloneSearchResponse,
)
from app.services import discovery_service
from app.services.search.standalone import execute_standalone_search

router = APIRouter(tags=["Prior Art Discovery"])


@router.get(
    "/search",
    response_model=StandaloneSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Standalone keyword search across prior-art and research providers",
    description=(
        "Search OpenAlex, Crossref, arXiv, Demo Patent Corpus, and optionally configured "
        "PatentsView without creating or modifying an invention record. Requires authentication."
    ),
    responses={
        400: {"description": "Invalid provider name supplied"},
        401: {"description": "Authentication required"},
        422: {"description": "Invalid search query, limit, or page parameter"},
    },
)
async def standalone_search(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str, Query(min_length=1, max_length=350, description="Keyword search query")],
    providers: Annotated[
        str | None,
        Query(
            max_length=200,
            description="Optional comma-separated provider list (openalex,crossref,arxiv,demo_patent_corpus,patentsview)",
        ),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50, description="Results per page (max 50)")] = 20,
    page: Annotated[int, Query(ge=1, le=20, description="1-based result page")] = 1,
) -> StandaloneSearchResponse:
    return await execute_standalone_search(
        q=q,
        providers=providers,
        limit=limit,
        page=page,
        db=db,
    )


@router.post(
    "/inventions/{invention_id}/discover",
    response_model=SearchRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate search queries and discover prior-art publications & demo patents",
)
async def discover_prior_art(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    payload: DiscoverPriorArtRequest | None = Body(default=None),
) -> SearchRunResponse:
    return await discovery_service.discover_prior_art(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        payload=payload,
    )


@router.get(
    "/inventions/{invention_id}/sources",
    response_model=InventionSourcesListResponse,
    status_code=status.HTTP_200_OK,
    summary="List ranked prior-art sources discovered for an invention",
)
async def list_invention_sources(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    search_run_id: Annotated[uuid.UUID | None, Query()] = None,
) -> InventionSourcesListResponse:
    return discovery_service.list_invention_sources(
        db=db,
        invention_id=invention_id,
        current_user=current_user,
        search_run_id=search_run_id,
    )


@router.get(
    "/inventions/{invention_id}/search-runs",
    response_model=SearchRunListResponse,
    status_code=status.HTTP_200_OK,
    summary="List prior-art discovery search runs for an invention",
)
async def list_invention_search_runs(
    invention_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SearchRunListResponse:
    return discovery_service.list_invention_search_runs(
        db=db, invention_id=invention_id, current_user=current_user
    )


@router.get(
    "/sources/{source_id}",
    response_model=SourceDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get normalized metadata and match details for a retrieved source document",
)
async def get_source_detail(
    source_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SourceDetailResponse:
    return discovery_service.get_source_detail(
        db=db, source_id=source_id, current_user=current_user
    )


@router.get(
    "/search-runs/{run_id}",
    response_model=SearchRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full details of a prior-art search run",
)
async def get_search_run(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SearchRunResponse:
    return discovery_service.get_search_run_detail(
        db=db, run_id=run_id, current_user=current_user
    )
