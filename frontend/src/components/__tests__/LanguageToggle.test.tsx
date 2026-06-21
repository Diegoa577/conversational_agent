import { describe, expect, it, vi } from 'vitest';
import userEvent from '@testing-library/user-event';
import { render, screen } from '../../test/test-utils';
import { LanguageToggle } from '../LanguageToggle';

const languages = [
  { code: 'en', label: 'EN' },
  { code: 'es', label: 'ES' },
];

describe('LanguageToggle', () => {
  it('renders all language options', () => {
    render(
      <LanguageToggle
        value="en"
        onChange={vi.fn()}
        languages={languages}
      />,
    );

    expect(screen.getByRole('button', { name: /english/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /spanish/i })).toBeInTheDocument();
  });

  it('marks the current value as selected', () => {
    render(
      <LanguageToggle
        value="es"
        onChange={vi.fn()}
        languages={languages}
      />,
    );

    expect(screen.getByRole('button', { name: /spanish/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('calls onChange when a different language is selected', async () => {
    const onChange = vi.fn();
    render(
      <LanguageToggle
        value="en"
        onChange={onChange}
        languages={languages}
      />,
    );

    await userEvent.click(screen.getByRole('button', { name: /spanish/i }));

    expect(onChange).toHaveBeenCalledWith('es');
  });

  it('uses default languages when none are provided', () => {
    render(<LanguageToggle value="en" onChange={vi.fn()} />);

    expect(screen.getByRole('button', { name: /english/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /spanish/i })).toBeInTheDocument();
  });
});
