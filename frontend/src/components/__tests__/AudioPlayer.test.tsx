import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import userEvent from '@testing-library/user-event';
import { render, screen, waitFor } from '../../test/test-utils';
import { AudioPlayer } from '../AudioPlayer';

describe('AudioPlayer', () => {
  let pauseSpy: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    pauseSpy = vi.fn();

    class MockAudio {
      currentTime = 0;
      onended: (() => void) | null = null;
      onpause: (() => void) | null = null;
      onplay: (() => void) | null = null;
      onerror: (() => void) | null = null;

      play() {
        // Mirror how a real audio element fires onplay when playback starts.
        this.onplay?.();
        return Promise.resolve();
      }

      pause = pauseSpy;
    }

    vi.stubGlobal('Audio', MockAudio);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders a play button with accessible label', () => {
    render(<AudioPlayer base64Audio="fakebase64" />);

    expect(
      screen.getByRole('button', { name: /play audio/i }),
    ).toBeInTheDocument();
  });

  it('calls play when the button is clicked', async () => {
    render(<AudioPlayer base64Audio="fakebase64" />);

    await userEvent.click(screen.getByRole('button', { name: /play audio/i }));

    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: /stop audio/i }),
      ).toBeInTheDocument();
    });
  });

  it('switches back to play button when stop is clicked', async () => {
    render(<AudioPlayer base64Audio="fakebase64" />);

    await userEvent.click(screen.getByRole('button', { name: /play audio/i }));

    const stopButton = await screen.findByRole('button', {
      name: /stop audio/i,
    });

    await userEvent.click(stopButton);

    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: /play audio/i }),
      ).toBeInTheDocument();
    });

    expect(pauseSpy).toHaveBeenCalled();
  });
});
