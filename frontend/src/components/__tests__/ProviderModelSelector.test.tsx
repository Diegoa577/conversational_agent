import { describe, expect, it, vi } from 'vitest';
import userEvent from '@testing-library/user-event';
import { render, screen } from '../../test/test-utils';
import { ProviderModelSelector } from '../ProviderModelSelector';
import type { ProviderOption } from '../../api/types';

const providers: ProviderOption[] = [
  {
    id: 'openai',
    name: 'OpenAI',
    models: [
      { id: 'gpt-4o', name: 'GPT-4o' },
      { id: 'gpt-4o-mini', name: 'GPT-4o Mini' },
    ],
  },
  {
    id: 'gemini',
    name: 'Gemini',
    models: [{ id: 'gemini-pro', name: 'Gemini Pro' }],
  },
];

describe('ProviderModelSelector', () => {
  it('renders provider and model selects', () => {
    render(
      <ProviderModelSelector
        providers={providers}
        provider="openai"
        model="gpt-4o"
        onProviderChange={vi.fn()}
        onModelChange={vi.fn()}
      />,
    );

    expect(screen.getByRole('combobox', { name: /service/i })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: /^model$/i })).toBeInTheDocument();
  });

  it('renders nothing when providers list is empty', () => {
    const { container } = render(
      <ProviderModelSelector
        providers={[]}
        provider=""
        model=""
        onProviderChange={vi.fn()}
        onModelChange={vi.fn()}
      />,
    );

    expect(container.firstChild).toBeNull();
  });

  it('calls onProviderChange and resets model to first available model', async () => {
    const onProviderChange = vi.fn();
    const onModelChange = vi.fn();

    render(
      <ProviderModelSelector
        providers={providers}
        provider="openai"
        model="gpt-4o"
        onProviderChange={onProviderChange}
        onModelChange={onModelChange}
      />,
    );

    await userEvent.click(screen.getByRole('combobox', { name: /service/i }));
    await userEvent.click(screen.getByRole('option', { name: /gemini/i }));

    expect(onProviderChange).toHaveBeenCalledWith('gemini');
    expect(onModelChange).toHaveBeenCalledWith('gemini-pro');
  });

  it('calls onModelChange when a different model is selected', async () => {
    const onModelChange = vi.fn();

    render(
      <ProviderModelSelector
        providers={providers}
        provider="openai"
        model="gpt-4o"
        onProviderChange={vi.fn()}
        onModelChange={onModelChange}
      />,
    );

    await userEvent.click(screen.getByRole('combobox', { name: /^model$/i }));
    await userEvent.click(screen.getByRole('option', { name: /gpt-4o mini/i }));

    expect(onModelChange).toHaveBeenCalledWith('gpt-4o-mini');
  });

  it('disables selects when isLoading is true', () => {
    render(
      <ProviderModelSelector
        providers={providers}
        provider="openai"
        model="gpt-4o"
        onProviderChange={vi.fn()}
        onModelChange={vi.fn()}
        isLoading
      />,
    );

    expect(
      screen.getByRole('combobox', { name: /service/i }),
    ).toHaveAttribute('aria-disabled', 'true');
    expect(
      screen.getByRole('combobox', { name: /^model$/i }),
    ).toHaveAttribute('aria-disabled', 'true');
  });
});
