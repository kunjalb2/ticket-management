import { useCallback, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  api,
  errorDetail,
  type TriageSuggestionResult,
} from "../../api/client";

/**
 * AI triage suggestion mutation (feature 015, T011 / research D9).
 *
 * Latest-response-wins sequencing lives client-side (FR-013): every request
 * takes a monotonically increasing generation, and only the response of the
 * newest generation may surface — superseded responses are discarded. No
 * server state; `reset` (dismiss / submit-discard) bumps the generation so a
 * late in-flight response can never render again.
 */
export function useTriageSuggestion() {
  const generationRef = useRef(0);
  const [suggestion, setSuggestion] = useState<TriageSuggestionResult | null>(
    null,
  );

  const mutation = useMutation({
    mutationFn: async (description: string) => {
      const generation = ++generationRef.current;
      const { data, error, response } = await api.POST(
        "/api/tickets/triage-suggestion",
        { body: { description } },
      );
      if (error) throw new Error(await errorDetail(response, error));
      return { generation, data };
    },
    onSuccess: ({ generation, data }) => {
      if (generation === generationRef.current) {
        setSuggestion(data);
      }
    },
  });

  const reset = useCallback(() => {
    // Invalidate any in-flight response, then clear the strip.
    ++generationRef.current;
    setSuggestion(null);
  }, []);

  return {
    /** The latest accepted suggestion outcome (null = nothing shown). */
    suggestion,
    /** True only for the latest in-flight request. */
    isLoading: mutation.isPending,
    isError: mutation.isError,
    error: mutation.error,
    /** Explicit user action only (FR-001) — never auto-requested. */
    request: (description: string) => mutation.mutate(description),
    /** Discard strip + any in-flight response (dismiss / form submit). */
    reset,
  };
}
