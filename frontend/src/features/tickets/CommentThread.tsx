import { useState, type FormEvent } from "react";
import { MessageSquare, HelpCircle } from "lucide-react";
import {
  useAddComment,
  useTicketComments,
} from "./hooks";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Skeleton } from "../../components/ui/Skeleton";
import { useToast } from "../../components/ui/Toast";
import { formatDate } from "../../lib/format";
import { roleLabel } from "../../auth/AuthContext";
import type { TicketComment } from "../../api/client";

/** Question flag badge (FR-011) — warning palette consistent with Badge.tsx. */
function QuestionBadge() {
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700"
      data-testid="question-badge"
    >
      <HelpCircle size={12} aria-hidden />
      Question
    </span>
  );
}

function CommentItem({ comment }: { comment: TicketComment }) {
  return (
    <li className="border-b border-gray-100 py-3 last:border-b-0" data-testid="comment-item">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-gray-900">
          {comment.author.full_name} ({roleLabel(comment.author.role)})
        </span>
        {comment.is_question && <QuestionBadge />}
        <time className="text-xs text-gray-400" dateTime={comment.created_at}>
          {formatDate(comment.created_at)}
        </time>
      </div>
      <p className="mt-1 whitespace-pre-wrap text-sm text-gray-800">{comment.body}</p>
    </li>
  );
}

export function CommentThread({ ticketId }: { ticketId: number }) {
  const comments = useTicketComments(ticketId);
  const addComment = useAddComment(ticketId);
  const { show } = useToast();
  const [body, setBody] = useState("");
  const [isQuestion, setIsQuestion] = useState(false);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!body.trim() || addComment.isPending) return;
    addComment.mutate(
      { body, is_question: isQuestion },
      {
        onSuccess: () => {
          setBody("");
          setIsQuestion(false);
          show({ kind: "success", message: "Comment added" });
        },
        onError: (error: Error) => {
          // Textarea content is deliberately preserved (FR-028).
          show({ kind: "error", message: error.message || "Failed to add comment" });
        },
      },
    );
  };

  return (
    <section className="rounded-lg bg-white p-4 shadow" aria-label="Comments">
      <h3 className="mb-3 font-semibold">Comments</h3>

      {comments.isLoading ? (
        <div className="space-y-2" data-testid="comments-loading">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-3/4" />
        </div>
      ) : comments.isError ? (
        <p className="text-sm text-red-600">
          {(comments.error as Error)?.message ?? "Failed to load comments"}
        </p>
      ) : (comments.data?.length ?? 0) === 0 ? (
        <EmptyState
          icon={MessageSquare}
          title="No comments yet"
          message="Ask a question or share a status update below."
        />
      ) : (
        <ul data-testid="comment-list">
          {(comments.data ?? []).map((comment) => (
            <CommentItem key={comment.id} comment={comment} />
          ))}
        </ul>
      )}

      <form onSubmit={submit} className="mt-4 space-y-2" data-testid="comment-form">
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Write a comment…"
          rows={3}
          maxLength={5000}
          className="w-full rounded-md border border-gray-300 p-2 text-sm focus:border-blue-500 focus:outline-none"
          aria-label="Comment text"
        />
        <div className="flex items-center justify-between">
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              type="checkbox"
              checked={isQuestion}
              onChange={(e) => setIsQuestion(e.target.checked)}
              data-testid="mark-question"
            />
            Mark as question
          </label>
          <Button type="submit" variant="primary" loading={addComment.isPending}>
            Comment
          </Button>
        </div>
      </form>
    </section>
  );
}
