"""Unit tests for live Page comment retrieval; all Meta calls are mocked."""
import pytest

from app import comments
from app.facebook_service import MetaAPIError


def test_comment_page_uses_stream_filter_and_only_server_token(monkeypatch):
    sent = []

    def fake_get(client, settings, path, token, *, params):
        sent.append((path, token, params.copy()))
        if "after" not in params:
            return {
                "data": [
                    {"id": "111", "message": "প্রথম মন্তব্য", "created_time": "2026-11-20T12:00:00+0000",
                     "from": {"name": "Example User"}},
                    {"id": "112", "message": "A reply with no author info"},
                ],
                "paging": {"next": "https://graph.facebook.com/next?access_token=HIDDEN",
                           "cursors": {"after": "cursor-2"}},
            }
        return {"data": [{"id": "113", "message": "Third comment"}], "paging": {}}

    monkeypatch.setattr(comments, "graph_get", fake_get)
    first = comments.fetch_comment_batch(None, None, "123456_789123", "server-page-token")
    assert len(first["comments"]) == 2
    assert first["comments"][0]["message"] == "প্রথম মন্তব্য"
    assert first["comments"][1]["author_name"] is None
    assert first["next_cursor"] == "cursor-2"
    assert sent[0][0] == "123456_789123/comments"
    assert sent[0][1] == "server-page-token"
    assert sent[0][2]["filter"] == "stream"
    assert sent[0][2]["limit"] == 100
    second = comments.fetch_comment_batch(None, None, "123456_789123", "server-page-token", "cursor-2")
    assert second["next_cursor"] is None
    assert second["comments"][0]["id"] == "113"
    assert sent[1][2]["after"] == "cursor-2"
    assert all("access_token" not in comment for comment in first["comments"])


@pytest.mark.parametrize("bad_id", ["../../me", "123/comments", "some-username", "", "demo:post"])
def test_rejects_untrusted_graph_paths(bad_id):
    with pytest.raises(MetaAPIError):
        comments.fetch_comment_batch(None, None, bad_id, "token")


def test_ignores_unusable_comment_records(monkeypatch):
    monkeypatch.setattr(
        comments, "graph_get",
        lambda *args, **kwargs: {
            "data": [{"message": "no id"}, {"id": "11", "message": "Good"}],
            "paging": {"next": "https://graph.facebook.com/next", "cursors": {"after": "token"}},
        },
    )
    result = comments.fetch_comment_batch(None, None, "123456", "token")
    assert [item["id"] for item in result["comments"]] == ["11"]
    assert result["next_cursor"] == "token"


def test_cursor_must_change(monkeypatch):
    monkeypatch.setattr(
        comments, "graph_get",
        lambda *args, **kwargs: {
            "data": [], "paging": {
                "next": "https://graph.facebook.com/next",
                "cursors": {"after": "same"},
            },
        },
    )
    assert comments.fetch_comment_batch(None, None, "123456", "token", "same")["next_cursor"] is None


def test_meta_permission_error_is_propagated_safely(monkeypatch):
    def denied(*args, **kwargs):
        raise MetaAPIError("Your Facebook account lacks the required Page permissions.", 403)
    monkeypatch.setattr(comments, "graph_get", denied)
    with pytest.raises(MetaAPIError) as exc:
        comments.fetch_comment_batch(None, None, "123456", "token")
    assert exc.value.status == 403
