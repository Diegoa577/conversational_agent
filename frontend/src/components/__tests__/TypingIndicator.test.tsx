import { describe, expect, it } from 'vitest';
import { render, screen } from '../../test/test-utils';
import { TypingIndicator } from '../TypingIndicator';

describe('TypingIndicator', () => {
  it('renders the typing indicator with correct aria label', () => {
    render(<TypingIndicator />);

    expect(screen.getByLabelText(/agent is typing/i)).toBeInTheDocument();
  });

  it('renders three animated dots', () => {
    render(<TypingIndicator />);

    const dots = screen.getByLabelText(/agent is typing/i).children;
    expect(dots).toHaveLength(3);
  });
});
