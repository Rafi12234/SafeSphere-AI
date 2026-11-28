"""Read-only Facebook Page-post comments for posts belonging to the active workspace.

Fetches Page-authorized public/user comments (including replies with filter=stream).
Never sends Meta tokens or Meta pagination URLs to the browser. Nothing is stored
and this endpoint does not invoke the fictional scan pipeline.
"""
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .facebook import _workspace_context
from .facebook_service import MetaAPIError, graph_get, require_facebook_setup
from .models import SocialPost
from .posts import _selected_connection
from .posts_service import decrypt_page_token

router = APIRouter(prefix="/posts", tags=["facebook-comments"])
SessionDep = Annotated[Session, Depends(get_db)]

COMMENT_FIELDS = "id,message,created_time,from"
COMMENTS_PER_PAGE = 100


def _comment_record(value: object) -> dict | None:
    if not isinstance(value, dict):
        return None
    ident = value.get("id")
    if not isinstance(ident, str) or not ident or len(ident) > 128:
        return None
    author = value.get("from")
    name = author.get("name") if isinstance(author, dict) else None
    author_provider_id = author.get("id") if isinstance(author, dict) else None
    created = value.get("created_time")
    message = value.get("message")
    return {
        "id": ident,
        "message": message[:20000] if isinstance(message, str) else None,
        "created_time": created if isinstance(created, str) and len(created) <= 64 else None,
        "author_name": name[:200] if isinstance(name, str) else None,
        "author_provider_id": author_provider_id if isinstance(author_provider_id, str) and 0 < len(author_provider_id) <= 128 else None,
    }


def fetch_comment_batch(
    client: httpx.Client, settings, post_id: str, token: str, after: str | None = None,
) -> dict:
    # post_id comes from our own SocialPost row, not an arbitrary Graph path.
    # A Page-owned post ID is numeric or pageId_postId; reject unexpected paths.
    import re
    if not re.fullmatch(r"[0-9]{1,32}(?:_[0-9]{1,32})?", post_id):
        raise MetaAPIError("Invalid Facebook Page post ID", 400)
    if after is not None and (not after or len(after) > 512):
        raise MetaAPIError("Invalid comment pagination cursor", 400)

    params: dict[str, str | int] = {
        "fields": COMMENT_FIELDS, "limit": COMMENTS_PER_PAGE, "filter": "stream",
    }
    if after is not None:
        params["after"] = after
    data = graph_get(client, settings, f"{post_id}/comments", token, params=params)
    items = data.get("data")
    if not isinstance(items, list):
        raise MetaAPIError("Meta returned an unexpected comment list", 502)

    comments = [record for item in items if (record := _comment_record(item)) is not None]
    paging = data.get("paging")
    next_cursor = None
    if isinstance(paging, dict) and paging.get("next"):
        cursors = paging.get("cursors")
        candidate = cursors.get("after") if isinstance(cursors, dict) else None
        if isinstance(candidate, str) and 0 < len(candidate) <= 512 and candidate != after:
            next_cursor = candidate
    return {"comments": comments, "next_cursor": next_cursor}


@router.get("/{post_id}/comments")
def list_real_post_comments(
    post_id: UUID,
    request: Request,
    db: SessionDep,
    after: str | None = Query(default=None, min_length=1, max_length=512),
):
    _, workspace_id = _workspace_context(request, db)
    connection = _selected_connection(db, workspace_id)
    if connection is None or connection.status != "connected":
        raise HTTPException(409, "Connect and select an active Facebook Page first")
    if connection.is_demo:
        raise HTTPException(403, "Fictional demo posts have no real Facebook comments")
    if not connection.encrypted_token:
        raise HTTPException(409, "Reconnect your Facebook Page to read comments")

    post = db.scalar(
        select(SocialPost).where(
            SocialPost.id == post_id,
            SocialPost.workspace_id == workspace_id,
            SocialPost.connection_id == connection.id,
            SocialPost.is_demo.is_(False),
        )
    )
    if post is None:
        raise HTTPException(404, "Selected post not found for this Facebook Page")

    settings = get_settings()
    require_facebook_setup(settings)
    try:
        token = decrypt_page_token(connection.encrypted_token, settings)
    except ValueError:
        raise HTTPException(409, "Stored Page token cannot be read. Reconnect your Page.") from None

    try:
        with httpx.Client(timeout=15.0, follow_redirects=False) as client:
            batch = fetch_comment_batch(client, settings, post.provider_post_id, token, after)
    except MetaAPIError as exc:
        if exc.status == 403:
            raise HTTPException(
                403,
                "Meta denied access to comments. Check the Page's permissions, "
                "especially pages_read_user_content; then reconnect the Page.",
            ) from None
        raise HTTPException(exc.status, exc.detail) from None

    return {
        "post_id": str(post.id),
        "provider_post_id": post.provider_post_id,
        "is_demo": False,
        "comments": [
            {k: v for k, v in row.items() if k != "author_provider_id"}
            for row in batch["comments"]
        ],
        "next_cursor": batch["next_cursor"],
        "has_more": batch["next_cursor"] is not None,
    }
