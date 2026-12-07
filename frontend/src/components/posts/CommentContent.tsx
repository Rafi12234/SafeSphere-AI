"use client";

import { useState } from "react";

export type CommentAttachmentData = {
  provider_type: string;
  media_type: string;
  preview_url: string | null;
  source_url: string | null;
  target_url: string | null;
  target_id: string | null;
  width: number | null;
  height: number | null;
};

type CommentContentProps = {
  message: string | null;
  attachment?: CommentAttachmentData | null;
  permalink?: string | null;
};

function AttachmentPreview({ attachment }: { attachment: CommentAttachmentData }) {
  const [failed, setFailed] = useState(false);
  const [videoFailed, setVideoFailed] = useState(false);
  const [gifFailed, setGifFailed] = useState(false);
  const { media_type: type, source_url: source, preview_url: preview } = attachment;
  const imageUrl = type === "gif" ? (!gifFailed && source) || preview : preview || (type === "image" ? source : null);
  const playable = type === "video" && source && !videoFailed;
  const label = type === "gif" ? "GIF" : type === "image" ? "Image" : type === "video" ? "Video" : "Media attachment";
  return (
    <div className="mt-2 space-y-2">
      <p className="text-xs font-medium">{label}{type === "video" && !playable ? " · playback unavailable" : type === "gif" && (!source || gifFailed) ? " · preview only" : ""}</p>
      {playable ? (
        <video src={source} poster={preview || undefined} controls preload="none" className="max-h-80 max-w-full rounded-md border" onError={() => setVideoFailed(true)} />
      ) : imageUrl && !failed ? (
        // eslint-disable-next-line @next/next/no-img-element -- signed provider URLs expire and must not be optimized/cached by Next
        <img src={imageUrl} alt={label + " from Facebook comment"} loading="lazy" referrerPolicy="no-referrer" className="max-h-80 max-w-full rounded-md border object-contain" onError={() => { if (type === "gif" && source && source !== preview && !gifFailed && preview) setGifFailed(true); else setFailed(true); }} />
      ) : (
        <p className="text-xs text-muted-foreground">Media preview unavailable or expired. Refresh comments or open the original comment.</p>
      )}
      {attachment.target_url && (
        <a href={attachment.target_url} target="_blank" rel="noopener noreferrer" className="text-xs underline underline-offset-2">Open attachment</a>
      )}
    </div>
  );
}

export function CommentContent({ message, attachment, permalink }: CommentContentProps) {
  return (
    <>
      {message?.trim() ? <p className="text-sm mt-1 whitespace-pre-wrap break-words">{message}</p> :
        !attachment && <p className="text-sm mt-1 text-muted-foreground">[No accessible text or attachment]</p>}
      {attachment && <AttachmentPreview key={(attachment.source_url || "") + (attachment.preview_url || "")} attachment={attachment} />}
      {permalink && <a href={permalink} target="_blank" rel="noopener noreferrer" className="block mt-2 text-xs underline underline-offset-2">View original Facebook comment</a>}
    </>
  );
}
