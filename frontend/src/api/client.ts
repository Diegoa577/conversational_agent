import axios, { isAxiosError } from 'axios';
import type {
  AudioMessageRequest,
  AudioMessageResponse,
  Conversation,
  ConversationUpdateRequest,
  ProviderCatalogResponse,
  SendMessageRequest,
  SendMessageResponse,
  SynthesisRequest,
} from './types';

// Use an explicit API base URL if provided; otherwise fall back to the same origin.
// This lets the Vite dev proxy or the FastAPI static-file server work without configuration.
const API_URL = import.meta.env.VITE_API_URL || '';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 60000,
});

export async function createConversation(): Promise<Conversation> {
  const response = await api.post<Conversation>('/conversations');
  return response.data;
}

export async function getConversations(
  options: { signal?: AbortSignal } = {},
): Promise<Conversation[]> {
  const response = await api.get<Conversation[]>('/conversations', {
    signal: options.signal,
  });
  return response.data;
}

export async function getConversation(
  conversationId: string,
  options: { signal?: AbortSignal } = {},
): Promise<Conversation> {
  const response = await api.get<Conversation>(`/conversations/${conversationId}`, {
    signal: options.signal,
  });
  return response.data;
}

export async function updateConversation(
  conversationId: string,
  payload: ConversationUpdateRequest,
  options: { signal?: AbortSignal } = {},
): Promise<Conversation> {
  const response = await api.patch<Conversation>(
    `/conversations/${conversationId}`,
    payload,
    { signal: options.signal },
  );
  return response.data;
}

export async function deleteConversation(
  conversationId: string,
  options: { signal?: AbortSignal } = {},
): Promise<void> {
  await api.delete(`/conversations/${conversationId}`, { signal: options.signal });
}

export async function sendMessage(
  conversationId: string,
  payload: SendMessageRequest,
  options: { signal?: AbortSignal } = {},
): Promise<SendMessageResponse> {
  const response = await api.post<SendMessageResponse>(
    `/conversations/${conversationId}/messages`,
    payload,
    { signal: options.signal },
  );
  return response.data;
}

export async function getProviders(
  options: { signal?: AbortSignal } = {},
): Promise<ProviderCatalogResponse> {
  const response = await api.get<ProviderCatalogResponse>('/providers', {
    signal: options.signal,
  });
  return response.data;
}

export async function getLanguages(
  options: { signal?: AbortSignal } = {},
): Promise<string[]> {
  const response = await api.get<string[]>('/languages', {
    signal: options.signal,
  });
  return response.data;
}

export async function sendAudioMessage(
  conversationId: string,
  payload: AudioMessageRequest,
  options: { signal?: AbortSignal } = {},
): Promise<AudioMessageResponse> {
  const formData = new FormData();
  formData.append('audio', payload.audio, 'message.webm');
  formData.append('provider', payload.provider);
  formData.append('model', payload.model);
  if (payload.language) {
    formData.append('language', payload.language);
  }
  formData.append('synthesize_reply', String(payload.synthesize_reply ?? true));

  const response = await api.post<AudioMessageResponse>(
    `/conversations/${conversationId}/audio-messages`,
    formData,
    {
      signal: options.signal,
      headers: {
        // Let the browser set the correct multipart boundary.
        'Content-Type': 'multipart/form-data',
      },
    },
  );
  return response.data;
}

export async function synthesizeSpeech(request: SynthesisRequest): Promise<Blob> {
  const response = await api.post('/speech/synthesize', request, {
    responseType: 'blob',
  });
  return response.data;
}

/**
 * Extract a human-readable message from an Axios error response.
 *
 * FastAPI returns 422 details either as a string or as a list of Pydantic
 * validation errors. This helper normalizes both shapes so the UI can show
 * something useful instead of a generic message.
 */
export function getBackendErrorMessage(error: unknown, fallback: string): string {
  if (!isAxiosError(error) || !error.response) {
    return fallback;
  }

  const data = error.response.data;
  if (typeof data === 'string') {
    return data || fallback;
  }

  if (data && typeof data === 'object') {
    if (typeof data.detail === 'string') {
      return data.detail || fallback;
    }
    if (Array.isArray(data.detail)) {
      const messages = data.detail
        .map((item: { msg?: string; loc?: string[] }) => item.msg)
        .filter(Boolean);
      if (messages.length > 0) {
        return messages.join('; ');
      }
    }
  }

  return fallback;
}
