// Transitional preparation UI only. No model inference or fabricated progress.
export type PreparationState = {
  post_id: string;
  status: "not_imported" | "pending" | "running" | "retry" | "completed" | "failed" | "cancelled";
  last_success_at: string | null;
};
export type PreparationAction = { postIds: string[]; mode: "history" | "window"; label: string };

export function isActive(status: string) {
  return status === "pending" || status === "running" || status === "retry";
}

// One action at a time. Never restart completed history as a routine update.
export function preparationAction(ids: string[], states: PreparationState[], windowEnabled: boolean): PreparationAction | null {
  const selected = new Set(ids);
  const eligible = states.filter(s => selected.has(s.post_id) && !isActive(s.status));
  const initial = eligible.filter(s => !s.last_success_at && ["not_imported","failed","cancelled","completed"].includes(s.status));
  if (initial.length) return {postIds: initial.map(s => s.post_id),mode:"history",label:"Prepare comments"};
  const ready = eligible.filter(s => !!s.last_success_at);
  return windowEnabled && ready.length ? {postIds:ready.map(s=>s.post_id),mode:"window",label:"Check for updates"} : null;
}

export function preparationLabel(state?: PreparationState): string {
  if (!state) return "Status unavailable";
  switch (state.status) {
    case "not_imported": return "Ready to prepare";
    case "pending": return "Waiting to retrieve comments";
    case "running": return "Retrieving comments";
    case "retry": return "Waiting to retry";
    case "failed": return "Retrieval incomplete";
    case "cancelled": return "Retrieval stopped";
    case "completed": return state.last_success_at ? "Comments prepared" : "Retrieval finished";
  }
}
