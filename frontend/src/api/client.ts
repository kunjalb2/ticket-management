import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

/**
 * API base URL from the typed frontend environment (feature 010,
 * contracts/frontend-env.md). Empty/undefined keeps same-origin relative
 * calls — identical to the pre-010 behavior.
 */
export function getApiBaseUrl(): string {
  return import.meta.env.VITE_API_BASE_URL ?? "";
}

/**
 * Typed API client generated from the backend OpenAPI schema (research D3).
 * The schema is the single source of truth for frontend types (Constitution II/IV).
 */
export const api = createClient<paths>({
  credentials: "include",
  baseUrl: getApiBaseUrl(),
});

export type UserPublic = components["schemas"]["UserPublic"];
export type Team = components["schemas"]["TeamOut"];
export type MemberPublic = components["schemas"]["MemberPublic"];
export type SkillItem = components["schemas"]["SkillItem"];
export type SkillProfile = components["schemas"]["SkillProfileOut"];
export type UserHistoryItem = components["schemas"]["UserHistoryItemOut"];
export type Category = components["schemas"]["CategoryOut"];
export type Ticket = components["schemas"]["TicketOut"];
export type TicketHistoryEntry = components["schemas"]["TicketHistoryOut"];
export type TicketComment = components["schemas"]["CommentOut"];
export type CommentCreateInput = components["schemas"]["CommentCreate"];
export type Notification = components["schemas"]["NotificationOut"];
export type NotificationType = components["schemas"]["NotificationType"];
export type Dashboard = components["schemas"]["Dashboard"];
export type TicketStatus = components["schemas"]["TicketStatus"];
export type TicketPriority = components["schemas"]["TicketPriority"];
export type HistoryEventType = components["schemas"]["HistoryEventType"];
// Feature 015 — AI triage suggestions (types from the generated schema).
export type TriageSuggestionResult =
  components["schemas"]["TriageSuggestionResult"];
export type TriageCategoryRef = components["schemas"]["TriageCategoryRef"];
export type TriageNoSuggestionReason = NonNullable<
  TriageSuggestionResult["reason"]
>;
export type TriageSuggestionContext =
  components["schemas"]["TriageSuggestionContext"];
export type TriageInsights = components["schemas"]["TriageInsights"];
export type TriageCategoryOverride =
  components["schemas"]["TriageCategoryOverride"];
// Feature 016 — escalation risk flags (types from the generated schema).
export type EscalationFlags = components["schemas"]["EscalationFlagsOut"];
export type EscalationFlag = components["schemas"]["EscalationFlagOut"];
export type EscalationSummary = components["schemas"]["EscalationSummaryOut"];
export type EscalationApplyInput =
  components["schemas"]["EscalationApplyRequest"];
export type EscalationApplyOut =
  components["schemas"]["EscalationApplyOut"];
export type EscalationDismissOut =
  components["schemas"]["EscalationDismissOut"];

export type Role = UserPublic["role"];
export type ProficiencyLevel = "Beginner" | "Intermediate" | "Expert";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

/** Uniform error extraction: the backend always returns { detail } on 4xx. */
export async function errorDetail(
  response: Response,
  body: unknown,
): Promise<string> {
  const detail =
    typeof body === "object" &&
    body !== null &&
    "detail" in body &&
    typeof (body as { detail: unknown }).detail === "string"
      ? (body as { detail: string }).detail
      : `Request failed (${response.status})`;
  return detail;
}

// --- Feature 013: Ticket Assistant (contracts/assistant-api.md) ----------------
export type AssistantMessage = components["schemas"]["AssistantMessageOut"];
export type TicketDraftPayload = components["schemas"]["TicketDraftPayload"];
export type CommentDraftPayload = components["schemas"]["CommentDraftPayload"];
export type AssistantPendingAction =
  components["schemas"]["TicketPendingActionResponse"] | components["schemas"]["CommentPendingActionResponse"];
export type AssistantThread = components["schemas"]["AssistantThreadResponse"];
export type AssistantTurn = components["schemas"]["AssistantTurnResponse"];
