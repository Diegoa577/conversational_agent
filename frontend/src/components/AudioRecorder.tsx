import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, CircularProgress, IconButton, Tooltip, useTheme } from '@mui/material';
import MicIcon from '@mui/icons-material/Mic';
import StopIcon from '@mui/icons-material/Stop';
import { useTranslation } from 'react-i18next';

interface AudioRecorderProps {
  onRecordingComplete: (audioBlob: Blob) => void;
  disabled?: boolean;
}

const MIN_RECORDING_BYTES = 1024;

function selectMimeType(): string {
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/mp4',
  ];
  for (const candidate of candidates) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate;
    }
  }
  return '';
}

/**
 * Click-to-record microphone button.
 *
 * Tap once to start recording, tap again to stop and send the audio message.
 * The server normalizes the audio to 16 kHz WAV before transcribing it.
 */
export function AudioRecorder({ onRecordingComplete, disabled }: AudioRecorderProps) {
  const theme = useTheme();
  const { t } = useTranslation();
  const [isRecording, setIsRecording] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const isStartingRef = useRef(false);
  const isMountedRef = useRef(true);

  const stopStream = useCallback(() => {
    const stream = streamRef.current;
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }, []);

  const finalizeRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (!recorder) {
      return;
    }

    const mimeType = recorder.mimeType || 'audio/webm';
    const audioBlob = new Blob(chunksRef.current, { type: mimeType });

    // Ignore tiny/empty recordings caused by accidental taps.
    if (audioBlob.size < MIN_RECORDING_BYTES) {
      if (isMountedRef.current) {
        setError(t('audioRecorder.tooShort'));
      }
      stopStream();
      if (isMountedRef.current) {
        setIsRecording(false);
      }
      mediaRecorderRef.current = null;
      return;
    }

    if (isMountedRef.current) {
      setError(null);
      onRecordingComplete(audioBlob);
      setIsRecording(false);
    }
    stopStream();
    mediaRecorderRef.current = null;
  }, [onRecordingComplete, stopStream, t]);

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== 'inactive') {
      try {
        recorder.requestData();
      } catch {
        // ignore
      }
      recorder.stop();
    }
    // Do NOT clear the ref here; finalizeRecording needs it to build the Blob.
    // The ref is cleared inside finalizeRecording once the blob is processed.
  }, []);

  const startRecording = useCallback(async () => {
    if (isStartingRef.current || mediaRecorderRef.current) {
      return;
    }

    isStartingRef.current = true;
    if (isMountedRef.current) {
      setIsStarting(true);
      setError(null);
    }
    chunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const mimeType = selectMimeType();
      if (!mimeType) {
        if (isMountedRef.current) {
          setError(t('audioRecorder.notSupported'));
        }
        stopStream();
        return;
      }

      const mediaRecorder = new MediaRecorder(stream, { mimeType });
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        // Give the browser a tick to flush the final dataavailable event.
        window.setTimeout(finalizeRecording, 0);
      };

      mediaRecorder.onerror = () => {
        if (isMountedRef.current) {
          setError(t('audioRecorder.failed'));
          setIsRecording(false);
        }
        stopStream();
        mediaRecorderRef.current = null;
      };

      // Request data periodically so the final blob is well-formed.
      mediaRecorder.start(1000);
      if (isMountedRef.current) {
        setIsRecording(true);
      }
    } catch {
      if (isMountedRef.current) {
        setError(t('audioRecorder.denied'));
      }
    } finally {
      isStartingRef.current = false;
      if (isMountedRef.current) {
        setIsStarting(false);
      }
    }
  }, [finalizeRecording, stopStream, t]);

  useEffect(() => {
    return () => {
      isMountedRef.current = false;
      stopRecording();
      stopStream();
    };
  }, [stopRecording, stopStream]);

  const handleClick = () => {
    if (disabled || isStartingRef.current) {
      return;
    }

    if (isRecording) {
      stopRecording();
    } else {
      void startRecording();
    }
  };

  const handleContextMenu = (event: React.MouseEvent) => {
    // Prevent the long-press context menu on mobile from blocking recording.
    event.preventDefault();
  };

  const buttonLabel = isRecording
    ? t('audioRecorder.stop')
    : t('audioRecorder.start');

  return (
    <Tooltip title={buttonLabel}>
      <Box
        sx={{
          position: 'relative',
          display: 'inline-block',
        }}
      >
        <IconButton
          color={isRecording ? 'error' : 'primary'}
          onClick={handleClick}
          onContextMenu={handleContextMenu}
          disabled={disabled || isStarting}
          aria-label={buttonLabel}
          sx={{
            width: 48,
            height: 48,
            flexShrink: 0,
            backgroundColor: isRecording
              ? theme.palette.error.main
              : theme.palette.primary.main,
            color: '#FFFFFF',
            touchAction: 'manipulation',
            userSelect: 'none',
            WebkitTouchCallout: 'none',
            '&:hover': {
              backgroundColor: isRecording
                ? theme.palette.error.dark
                : theme.palette.primary.dark,
            },
            '&.Mui-disabled': {
              backgroundColor: theme.palette.action.disabledBackground,
              color: theme.palette.action.disabled,
            },
            animation: isRecording ? 'pulse 1.5s infinite' : 'none',
            '@keyframes pulse': {
              '0%': { boxShadow: `0 0 0 0 ${theme.palette.error.main}80` },
              '70%': { boxShadow: `0 0 0 10px ${theme.palette.error.main}00` },
              '100%': { boxShadow: `0 0 0 0 ${theme.palette.error.main}00` },
            },
          }}
        >
          {isStarting ? (
            <CircularProgress size={24} thickness={4} sx={{ color: '#FFFFFF' }} />
          ) : isRecording ? (
            <StopIcon />
          ) : (
            <MicIcon />
          )}
        </IconButton>
        {error && (
          <Box
            role="alert"
            aria-live="assertive"
            sx={{
              position: 'absolute',
              bottom: -24,
              left: 0,
              right: 0,
              textAlign: 'center',
              fontSize: 12,
              color: 'error.main',
              whiteSpace: 'nowrap',
              zIndex: 1,
            }}
          >
            {error}
          </Box>
        )}
      </Box>
    </Tooltip>
  );
}
