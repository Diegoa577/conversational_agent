import { describe, expect, it, vi } from 'vitest';
import userEvent from '@testing-library/user-event';
import { render, screen, waitFor } from '../../test/test-utils';
import { MessageBubble } from '../MessageBubble';
import type { Message } from '../../api/types';

const baseMessage: Message = {
  id: '1',
  role: 'assistant',
  content: 'How can I help you?',
  timestamp: '2026-06-21T12:00:00Z',
};

const userMessage: Message = {
  id: '2',
  role: 'user',
  content: 'My order is late.',
  timestamp: '2026-06-21T12:01:00Z',
};

describe('MessageBubble', () => {
  it('renders assistant message content', () => {
    render(<MessageBubble message={baseMessage} />);

    expect(screen.getByText('How can I help you?')).toBeInTheDocument();
    expect(screen.getByLabelText(/support agent message/i)).toBeInTheDocument();
  });

  it('renders user message content', () => {
    render(<MessageBubble message={userMessage} />);

    expect(screen.getByText('My order is late.')).toBeInTheDocument();
    expect(screen.getByLabelText(/you message/i)).toBeInTheDocument();
  });

  it('renders system message as centered caption', () => {
    const systemMessage: Message = {
      id: '3',
      role: 'system',
      content: 'Conversation started',
      timestamp: '2026-06-21T12:00:00Z',
    };

    render(<MessageBubble message={systemMessage} />);

    expect(screen.getByText('Conversation started')).toBeInTheDocument();
  });

  it('separates empathy message from main content when present', () => {
    const message: Message = {
      ...baseMessage,
      empathyMessage: 'I understand your frustration.',
      content: 'I understand your frustration. Let me help you.',
    };

    render(<MessageBubble message={message} />);

    expect(screen.getByText('I understand your frustration.')).toBeInTheDocument();
    expect(screen.getByText('Let me help you.')).toBeInTheDocument();
  });

  it('shows read aloud button for assistant messages when onReadAloud is provided', () => {
    render(<MessageBubble message={baseMessage} onReadAloud={vi.fn()} />);

    expect(
      screen.getByRole('button', { name: /read message aloud/i }),
    ).toBeInTheDocument();
  });

  it('does not show read aloud button for user messages', () => {
    render(<MessageBubble message={userMessage} onReadAloud={vi.fn()} />);

    expect(
      screen.queryByRole('button', { name: /read message aloud/i }),
    ).not.toBeInTheDocument();
  });

  it('calls onReadAloud and switches to stop button when read aloud is triggered', async () => {
    const cleanup = vi.fn();
    const onReadAloud = vi.fn().mockResolvedValue(cleanup);

    render(<MessageBubble message={baseMessage} onReadAloud={onReadAloud} />);

    await userEvent.click(screen.getByRole('button', { name: /read message aloud/i }));

    await waitFor(() => {
      expect(onReadAloud).toHaveBeenCalledWith('How can I help you?');
    });

    expect(
      screen.getByRole('button', { name: /stop reading aloud/i }),
    ).toBeInTheDocument();
  });

  it('shows an error message when read aloud fails', async () => {
    const onReadAloud = vi.fn().mockRejectedValue(new Error('Audio failed'));

    render(<MessageBubble message={baseMessage} onReadAloud={onReadAloud} />);

    await userEvent.click(screen.getByRole('button', { name: /read message aloud/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/could not play audio/i);
    });
  });
});
