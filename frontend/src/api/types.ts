export type ProblemCategory =
  | 'order_status'
  | 'refund'
  | 'product_defect'
  | 'delivery'
  | 'account'
  | 'other';

export type UrgencyLevel = 'low' | 'medium' | 'high';

export interface CustomerIssue {
  order_number: string;
  category: ProblemCategory;
  category_label: string | null;
  description: string;
  urgency: UrgencyLevel;
  urgency_label: string | null;
}

export interface IssueSummary {
  key_points: string[];
  sentiment: string;
}

export interface ConversationFlags {
  requires_escalation: boolean;
  empathy_injected: boolean;
}

export interface ConversationFlagsUpdate {
  requires_escalation?: boolean;
  empathy_injected?: boolean;
}

export interface ConversationUpdateRequest {
  language?: string;
  is_complete?: boolean;
  flags?: ConversationFlagsUpdate;
}

export interface Message {
  /** Stable id for rendering keys and deduplication. */
  id: string;
  role: 'system' | 'user' | 'assistant';
  content: string;
  timestamp: string;
  /** Optional base64-encoded audio for TTS replies (assistant messages only). */
  audioBase64?: string;
  /** Optional empathy message injected by the backend for frustrated customers. */
  empathyMessage?: string;
}

export interface Conversation {
  id: string;
  messages: Message[];
  extracted_issue: CustomerIssue | null;
  summary: IssueSummary | null;
  is_complete: boolean;
  language: string;
  flags: ConversationFlags;
  created_at: string;
  updated_at: string;
}

export interface ModelOption {
  id: string;
  name: string;
}

export interface ProviderOption {
  id: string;
  name: string;
  models: ModelOption[];
}

export interface ProviderCatalogResponse {
  providers: ProviderOption[];
}

export interface SendMessageRequest {
  content: string;
  provider: string;
  model: string;
  language?: string;
}

export interface SendMessageResponse {
  conversation_id: string;
  reply: string;
  extracted_issue: CustomerIssue | null;
  missing_fields: string[];
  summary: IssueSummary | null;
  is_complete: boolean;
  sentiment: string;
  language: string;
  requires_escalation: boolean;
  empathy_message: string | null;
  provider: string;
  model: string;
}

export interface AudioMessageResponse extends SendMessageResponse {
  transcription: string;
  reply_audio: string | null;
}

export interface AudioMessageRequest {
  audio: Blob;
  provider: string;
  model: string;
  language?: string;
  synthesize_reply?: boolean;
}

export interface TranscriptionResponse {
  text: string;
  language: string;
  confidence: number;
}

export interface SynthesisRequest {
  text: string;
  language?: string;
}

/** Languages supported by the UI. Populated from backend GET /languages. */
export const DEFAULT_LANGUAGES: ReadonlyArray<{ code: string; label: string }> = [
  { code: 'en', label: 'EN' },
  { code: 'es', label: 'ES' },
];
