"use client";

import { useRef, useState } from "react";
import { Loader2, MessageSquareText, RefreshCw } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import type { PostViewModel } from "@/lib/api/adapters";
import { CommentContent, type CommentAttachmentData } from "./CommentContent";

type FacebookComment = {
  id: string;
  message: string | null;
  attachment?: CommentAttachmentData | null;
  permalink?: string | null;
  created_time: string | null;
  author_name: string | null;
};
type CommentResponse = {
  post_id: string;
  comments: FacebookComment[];
  next_cursor: string | null;
  has_more: boolean;
};
type CommentState = {
  comments: FacebookComment[];
  nextCursor: string | null;
  started: boolean;
  loading: boolean;
  error: string | null;
  complete: boolean;
  reachedBatchLimit: boolean;
};
const INITIAL: CommentState = {
  comments: [], nextCursor: null, started: false, loading: false,
  error: null, complete: false, reachedBatchLimit: false,
};

export function SelectedPostComments({ posts, diagnosticOnly = false }: { posts: PostViewModel[]; diagnosticOnly?: boolean }) {
  const [results, setResults] = useState<Record<string, CommentState>>({});
  const stateRef = useRef<Record<string, CommentState>>({});
  const busy = useRef(new Set<string>());
  const [bulkLoading, setBulkLoading] = useState(false);

  function update(postId: string, patch: Partial<CommentState>) {
    const next = { ...(stateRef.current[postId] || INITIAL), ...patch };
    stateRef.current = { ...stateRef.current, [postId]: next };
    setResults(stateRef.current);
  }

  async function load(post: PostViewModel, allPages: boolean, refresh = false) {
    if (post.isDemo || busy.current.has(post.id)) return;
    if (diagnosticOnly) { allPages = false; refresh = true; }
    const previous = stateRef.current[post.id] || INITIAL;
    if (previous.complete && !refresh) return;
    busy.current.add(post.id);
    update(post.id, { loading: true, error: null, reachedBatchLimit: false });

    let cursor = refresh ? null : previous.started ? previous.nextCursor : null;
    let replaceOnFirstPage = refresh;
    const seen = new Set<string>();
    const maxPages = allPages && !diagnosticOnly ? 100 : 1; // Bounded per click; resume using the returned cursor.
    let pagesRead = 0;
    try {
      while (pagesRead < maxPages) {
        const suffix = cursor ? `?after=${encodeURIComponent(cursor)}` : "";
        const result = await apiClient<CommentResponse>(
          `/posts/${encodeURIComponent(post.id)}/comments${suffix}`
        );
        const current = stateRef.current[post.id] || INITIAL;
        const retained = replaceOnFirstPage ? [] : current.comments;
        const existing = new Set(retained.map((comment) => comment.id));
        const fresh = result.comments.filter((comment) => {
          if (existing.has(comment.id)) return false;
          existing.add(comment.id);
          return true;
        });
        const next = result.next_cursor && result.next_cursor !== cursor
          ? result.next_cursor : null;
        pagesRead++;
        update(post.id, {
          comments: [...retained, ...fresh],
          started: true,
          nextCursor: next,
          complete: !next,
        });
        replaceOnFirstPage = false;
        if (!next || seen.has(next)) break;
        seen.add(next);
        cursor = next;
      }
      if (pagesRead === maxPages && stateRef.current[post.id]?.nextCursor) {
        update(post.id, { reachedBatchLimit: true });
      }
    } catch (error) {
      update(post.id, {
        error: error instanceof Error ? error.message : "Could not fetch Facebook comments.",
      });
    } finally {
      busy.current.delete(post.id);
      update(post.id, { loading: false });
    }
  }

  async function loadAllSelected() {
    if (bulkLoading) return;
    setBulkLoading(true);
    try {
      // Sequential per post to avoid flooding Meta with concurrent requests.
      for (const post of posts) {
        await load(post, true);
      }
    } finally {
      setBulkLoading(false);
    }
  }

  if (posts.length === 0) return null;

  return (
    <section className="space-y-4" aria-label="Real Facebook comments of selected posts">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="font-semibold text-base flex items-center gap-2">
            <MessageSquareText className="size-5" /> Real Facebook comments
          </h3>
          <p className="text-xs text-muted-foreground mt-1">
            Read-only live comments and replies from the {posts.length} selected post(s).
            These are not AI scan results and are not saved to the database.
          </p>
        </div>
        <Button
          size="sm"
          onClick={loadAllSelected}
          disabled={bulkLoading || posts.every((p) => p.isDemo || results[p.id]?.complete)}
          className="gap-2"
        >
          {bulkLoading ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />}
          {bulkLoading ? "Retrieving comments..." : "Fetch comments for all selected posts"}
        </Button>
      </div>

      {posts.map((post) => {
        const entry = results[post.id] || INITIAL;
        return (
          <Card key={post.id} className="bg-card border">
            <CardContent className="p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium line-clamp-2">
                    {post.caption || `Facebook post ${post.providerPostId}`}
                  </p>
                  <p className="text-xs text-muted-foreground mt-1">
                    {entry.started
                      ? `${entry.comments.length} real comments retrieved${entry.complete ? " · End of available results" : " · More pages available"}`
                      : "Comments not fetched yet"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {!post.isDemo && entry.started && (
                    <Button size="sm" variant="outline" disabled={entry.loading || bulkLoading} onClick={() => load(post, true, true)}>
                      <RefreshCw className="size-3 mr-1" /> Refresh comments
                    </Button>
                  )}
                  {!post.isDemo && !entry.complete && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={entry.loading || bulkLoading}
                      onClick={() => load(post, false)}
                    >
                      {entry.loading ? "Loading..." : entry.started ? "Load next 100" : "View comments"}
                    </Button>
                  )}
                  {!post.isDemo && entry.started && !entry.complete && (
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={entry.loading || bulkLoading}
                      onClick={() => load(post, true)}
                    >
                      Load remaining
                    </Button>
                  )}
                </div>
              </div>

              {post.isDemo && (
                <p className="text-sm text-muted-foreground">
                  This is a fictional demo post. Real comments are not available.
                </p>
              )}
              {entry.error && (
                <p role="alert" className="text-sm text-destructive rounded-md border border-destructive/30 p-3">
                  {entry.error} {entry.nextCursor ? "Previously retrieved comments remain visible." : ""}
                </p>
              )}
              {entry.reachedBatchLimit && (
                <p className="text-xs text-muted-foreground">
                  Paused after 100 API pages to avoid excessive requests. Click Load remaining again to continue.
                </p>
              )}
              {entry.started && entry.complete && entry.comments.length === 0 && (
                <p className="text-sm text-muted-foreground">No accessible comments returned by Meta for this post.</p>
              )}

              {entry.comments.length > 0 && (
                <ol className="divide-y border-t">
                  {entry.comments.map((comment) => (
                    <li key={comment.id} className="py-3 first:pt-3 last:pb-0">
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                        <span className="font-semibold text-foreground">
                          {comment.author_name || "Facebook user"}
                        </span>
                        {comment.created_time && !Number.isNaN(Date.parse(comment.created_time)) && (
                          <time className="text-muted-foreground" dateTime={comment.created_time}>
                            {new Date(comment.created_time).toLocaleString()}
                          </time>
                        )}
                      </div>
                      <CommentContent message={comment.message} attachment={comment.attachment} permalink={comment.permalink} />
                    </li>
                  ))}
                </ol>
              )}
              {entry.loading && <p className="text-xs text-muted-foreground" aria-live="polite">Fetching another page from Meta...</p>}
            </CardContent>
          </Card>
        );
      })}
      <p className="text-xs text-muted-foreground">
        Meta only returns comments visible to the authorized Page token. Hidden/deleted/restricted
        comments and some author details may be unavailable; Meta may also limit deep pagination.
      </p>
    </section>
  );
}
