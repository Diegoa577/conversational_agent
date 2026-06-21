import { describe, expect, it } from 'vitest';
import { render, screen } from '../../test/test-utils';
import { ExtractedDataPanel } from '../ExtractedDataPanel';
import type { Conversation, SendMessageResponse } from '../../api/types';

const mockResponse: SendMessageResponse = {
  conversation_id: 'conv-1',
  reply: 'We are on it.',
  extracted_issue: {
    order_number: '12345',
    category: 'delivery',
    category_label: 'Delivery',
    description: 'Package is late.',
    urgency: 'high',
    urgency_label: 'High',
  },
  missing_fields: [],
  summary: {
    key_points: ['Order 12345 is late', 'Customer is frustrated'],
    sentiment: 'frustrated',
  },
  is_complete: true,
  sentiment: 'frustrated',
  language: 'en',
  requires_escalation: true,
  empathy_message: 'I am sorry to hear that.',
  provider: 'openai',
  model: 'gpt-4o',
};

describe('ExtractedDataPanel', () => {
  it('renders empty state when no data is provided', () => {
    render(<ExtractedDataPanel lastResponse={null} isLoading={false} />);

    expect(
      screen.getByText(/start chatting to extract issue details/i),
    ).toBeInTheDocument();
  });

  it('renders extracted issue details from lastResponse', () => {
    render(<ExtractedDataPanel lastResponse={mockResponse} isLoading={false} />);

    expect(screen.getByText('12345')).toBeInTheDocument();
    expect(screen.getByText('Package is late.')).toBeInTheDocument();
    expect(screen.getByText('Frustrated')).toBeInTheDocument();
  });

  it('shows escalation alert when requires_escalation is true', () => {
    render(<ExtractedDataPanel lastResponse={mockResponse} isLoading={false} />);

    expect(
      screen.getByText(/this conversation requires human escalation/i),
    ).toBeInTheDocument();
  });

  it('shows empathy alert when empathy message is present', () => {
    render(<ExtractedDataPanel lastResponse={mockResponse} isLoading={false} />);

    expect(
      screen.getByText(/empathy response was injected/i),
    ).toBeInTheDocument();
  });

  it('renders completion progress at 100% when all fields are present', () => {
    render(<ExtractedDataPanel lastResponse={mockResponse} isLoading={false} />);

    expect(screen.getByText(/ticket is complete and saved/i)).toBeInTheDocument();
  });

  it('falls back to conversation data when lastResponse is null', () => {
    const conversation: Conversation = {
      id: 'conv-1',
      messages: [],
      extracted_issue: mockResponse.extracted_issue,
      summary: mockResponse.summary,
      is_complete: true,
      language: 'en',
      flags: { requires_escalation: false, empathy_injected: false },
      created_at: '2026-06-21T12:00:00Z',
      updated_at: '2026-06-21T12:00:00Z',
    };

    render(
      <ExtractedDataPanel
        lastResponse={null}
        conversation={conversation}
        isLoading={false}
      />,
    );

    expect(screen.getByText('12345')).toBeInTheDocument();
  });

  it('shows loading indicator when isLoading is true', () => {
    render(<ExtractedDataPanel lastResponse={null} isLoading />);

    expect(screen.getByLabelText(/updating ticket summary/i)).toBeInTheDocument();
  });
});
