"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, Loader2, RefreshCw } from "lucide-react";
import { apiClient } from "@/lib/api/client";
import type { PostViewModel } from "@/lib/api/adapters";
import { CommentContent, type CommentAttachmentData } from "./CommentContent";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

type IngestionJob = {
  id: string;
  post_id: string;
  status: "pending" | "running" | "retry" | "completed" | "failed" | "cancelled";
  pages_fetched: number;
  comments_fetched: number;
  retry_count: number;
  last_error: string | null;
};
type StoredComment = {
  id: string;
  message: string | null;
  attachment?: CommentAttachmentData | null;
  permalink?: string | null;
  author_name: string | null;
  created_time: string | null;
};
type StoredPage = {
  comments: StoredComment[];
  has_more: boolean;
  next_after_id: string | null;
  enabled: boolean;
};
type StoredListState = {
  comments: StoredComment[];
  next: string | null;
  hasMore: boolean;
  loading: boolean;
  error: string | null;
  loaded: boolean;
};

export function PersistentCommentsPanel({ posts }: { posts: PostViewModel[] }) {
  const queryClient = useQueryClient();
  const [expandedPost, setExpandedPost] = useState<string | null>(null);
  const [cached, setCached] = useState<Record<string, StoredListState>>({});

  const { data, isLoading, error } = useQuery({
    queryKey: ["ingestion", "jobs"],
    queryFn: () => apiClient<{ enabled: boolean; jobs: IngestionJob[] }>("/ingestion/jobs?limit=100"),
    refetchInterval: (query) => {
      const jobs = query.state.data?.jobs || [];
      return jobs.some((job) => ["pending", "running", "retry"].includes(job.status)) ? 3000 : 15000;
    },
  });

  const enqueue = useMutation({
    mutationFn: (postIds: string[]) =>
      apiClient<{ jobs: IngestionJob[] }>("/ingestion/jobs", {
        method: "POST",
        body: JSON.stringify({ post_ids: postIds }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ingestion", "jobs"] }),
  });

  async function loadStored(postId: string, reset = false) {
    const old = cached[postId];
    if (old?.loading) return;
    const after = reset ? null : old?.next || null;
    setCached((current) => ({
      ...current,
      [postId]: { ...current[postId], comments: current[postId]?.comments || [],
        next: current[postId]?.next || null, hasMore: current[postId]?.hasMore || false,
        loaded: current[postId]?.loaded || false, loading: true, error: null },
    }));
    try {
      const suffix = after ? `&after_id=${encodeURIComponent(after)}` : "";
      const page = await apiClient<StoredPage>(
        `/ingestion/posts/${encodeURIComponent(postId)}/comments?limit=50${suffix}`
      );
      setCached((current) => {
        const previously = reset ? [] : current[postId]?.comments || [];
        const seen = new Set(previously.map((item) => item.id));
        return {
          ...current,
          [postId]: {
            comments: [...previously, ...page.comments.filter((item) => !seen.has(item.id))],
            next: page.next_after_id,
            hasMore: page.has_more,
            loading: false,
            error: null,
            loaded: true,
          },
        };
      });
    } catch (cause) {
      setCached((current) => ({
        ...current,
        [postId]: {
          ...(current[postId] || { comments: [], next: null, hasMore: false, loaded: false }),
          loading: false,
          error: cause instanceof Error ? cause.message : "Could not load saved comments.",
        },
      }));
    }
  }

  const realPosts = posts.filter((post) => !post.isDemo);

  return (
    <section className="space-y-3 border rounded-lg p-4 bg-card" aria-label="Background comment ingestion">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold flex items-center gap-2">
            <Database className="size-4" /> Persistent comment ingestion
          </h3>
          <p className="text-xs text-muted-foreground mt-1 max-w-2xl">
            Queue selected posts for background retrieval. The worker stores real comments in
            Neon in small deduplicated batches. AI scans are still separate demo data.
          </p>
        </div>
        <Button
          size="sm"
          disabled={isLoading || !data?.enabled || enqueue.isPending || !realPosts.length}
          onClick={() => enqueue.mutate(realPosts.map((post) => post.id))}
        >
          {enqueue.isPending ? <Loader2 className="size-4 animate-spin mr-2" /> :
            <Database className="size-4 mr-2" />}
          {enqueue.isPending ? "Queueing..." : "Save selected comments"}
        </Button>
      </div>
      {!isLoading && data && !data.enabled && (
        <p role="note" className="text-xs text-amber-700 dark:text-amber-300">
          Background ingestion is disabled until the Neon migration and Render worker are configured.
          The live read-only comment viewer above still works.
        </p>
      )}
      {error && (
        <p className="text-xs text-destructive" role="alert">
          Unable to retrieve ingestion status. Check database migration and backend deployment.
        </p>
      )}
      {enqueue.error && (
        <p role="alert" className="text-xs text-destructive">{enqueue.error.message}</p>
      )}

      {data?.enabled && realPosts.map((post) => {
        const job = data.jobs.find((candidate) => candidate.post_id === post.id);
        const isOpen = expandedPost === post.id;
        const stored = cached[post.id];
        return (
          <Card key={post.id}>
            <CardContent className="p-3 space-y-3">
              <div className="flex flex-wrap gap-3 justify-between items-center">
                <div className="min-w-0 flex-1">
                  <p className="text-sm line-clamp-1">{post.caption || post.providerPostId}</p>
                  <p className="text-xs text-muted-foreground mt-1">
                    {job
                      ? `${job.status} · ${job.pages_fetched} API pages · ${job.comments_fetched} comments fetched`
                      : "Not queued"}
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    if (isOpen) setExpandedPost(null);
                    else {
                      setExpandedPost(post.id);
                      void loadStored(post.id, true);
                    }
                  }}
                >
                  {isOpen ? "Hide saved comments" : "View saved comments"}
                </Button>
              </div>
              {job?.last_error && (
                <p role="alert" className="text-xs text-destructive">{job.last_error}</p>
              )}
              {isOpen && (
                <div className="border-t pt-3 space-y-3">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-muted-foreground">
                      {stored?.comments.length || 0} saved comments loaded
                    </p>
                    <Button size="sm" variant="ghost" disabled={stored?.loading}
                      onClick={() => loadStored(post.id, true)}>
                      <RefreshCw className="size-3 mr-1" /> Refresh
                    </Button>
                  </div>
                  {stored?.error && <p role="alert" className="text-xs text-destructive">{stored.error}</p>}
                  {stored?.loaded && stored.comments.length === 0 && (
                    <p className="text-xs text-muted-foreground">
                      No comments stored for this post yet. The worker may still be running.
                    </p>
                  )}
                  <ol className="divide-y">
                    {(stored?.comments || []).map((comment) => (
                      <li key={comment.id} className="py-2 text-sm">
                        <span className="text-xs font-medium">
                          {comment.author_name || "Facebook user"}
                        </span>
                        {comment.created_time && !Number.isNaN(Date.parse(comment.created_time)) && (
                          <span className="text-xs text-muted-foreground ml-2">
                            {new Date(comment.created_time).toLocaleString()}
                          </span>
                        )}
                        <CommentContent message={comment.message} attachment={comment.attachment} permalink={comment.permalink} />
                      </li>
                    ))}
                  </ol>
                  {stored?.loading && <p className="text-xs text-muted-foreground">Loading saved comments...</p>}
                  {stored?.hasMore && (
                    <Button size="sm" variant="outline" disabled={stored.loading}
                      onClick={() => loadStored(post.id)}>
                      Load 50 more saved comments
                    </Button>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        );
      })}
    </section>
  );
}
