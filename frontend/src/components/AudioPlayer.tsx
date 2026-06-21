import { useCallback, useEffect, useRef, useState } from 'react';
import { IconButton, Tooltip, Typography } from '@mui/material';
import VolumeUpIcon from '@mui/icons-material/VolumeUp';
import StopIcon from '@mui/icons-material/Stop';
import { useTranslation } from 'react-i18next';

interface AudioPlayerProps {
  base64Audio: string;
  mimeType?: string;
}

/**
 * Play button for base64-encoded audio (e.g. assistant TTS replies).
 */
export function AudioPlayer({ base64Audio, mimeType = 'audio/mpeg' }: AudioPlayerProps) {
  const { t } = useTranslation();
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playError, setPlayError] = useState<string | null>(null);

  // Reset the cached audio element whenever the source changes or the component unmounts.
  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
        audioRef.current = null;
      }
      setIsPlaying(false);
    };
  }, [base64Audio]);

  const handleToggle = useCallback(() => {
    setPlayError(null);

    if (!audioRef.current) {
      const audio = new Audio(`data:${mimeType};base64,${base64Audio}`);
      audio.onended = () => setIsPlaying(false);
      audio.onpause = () => setIsPlaying(false);
      audio.onplay = () => setIsPlaying(true);
      audio.onerror = () => {
        setIsPlaying(false);
        setPlayError(t('audioPlayer.error'));
      };
      audioRef.current = audio;
    }

    const audio = audioRef.current;
    if (isPlaying) {
      audio.pause();
      audio.currentTime = 0;
      setIsPlaying(false);
    } else {
      void audio.play().catch(() => {
        setIsPlaying(false);
        setPlayError(t('audioPlayer.error'));
      });
    }
  }, [base64Audio, mimeType, isPlaying, t]);

  const buttonLabel = isPlaying ? t('audioPlayer.stop') : t('audioPlayer.play');

  return (
    <Tooltip title={buttonLabel}>
      <IconButton
        size="small"
        onClick={handleToggle}
        aria-label={buttonLabel}
        aria-describedby={playError ? 'audio-player-error' : undefined}
      >
        {isPlaying ? <StopIcon fontSize="small" /> : <VolumeUpIcon fontSize="small" />}
        {playError && (
          <Typography
            id="audio-player-error"
            component="span"
            variant="caption"
            color="error"
            role="alert"
            aria-live="assertive"
            sx={{
              position: 'absolute',
              bottom: -18,
              left: '50%',
              transform: 'translateX(-50%)',
              whiteSpace: 'nowrap',
              fontSize: 10,
            }}
          >
            {playError}
          </Typography>
        )}
      </IconButton>
    </Tooltip>
  );
}
