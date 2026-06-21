import { useEffect, useRef, useState } from 'react';
import { Box, CircularProgress, IconButton, Paper, Typography } from '@mui/material';
import VolumeUpIcon from '@mui/icons-material/VolumeUp';
import StopIcon from '@mui/icons-material/Stop';
import { useTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';
import { AudioPlayer } from './AudioPlayer';
import type { Message } from '../api/types';

interface MessageBubbleProps {
  message: Message;
  onReadAloud?: (text: string) => Promise<(() => void) | void>;
  /** Whether voice synthesis features are enabled in the UI. */
  synthesizeReply?: boolean;
}

function parseEmpathy(message: Message): { empathy: string | null; content: string } {
  if (message.role !== 'assistant' || !message.empathyMessage) {
    return { empathy: null, content: message.content };
  }
  const empathy = message.empathyMessage;
  if (message.content.startsWith(empathy)) {
    return {
      empathy,
      content: message.content.slice(empathy.length).trim(),
    };
  }
  return { empathy, content: message.content };
}

export function MessageBubble({ message, onReadAloud, synthesizeReply = true }: MessageBubbleProps) {
  const { t, i18n } = useTranslation();
  const isUser = message.role === 'user';
  const [isSynthesizing, setIsSynthesizing] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [synthError, setSynthError] = useState<string | null>(null);
  const cleanupRef = useRef<(() => void) | void | null>(null);

  const { empathy: empathyPart, content: mainContent } = parseEmpathy(message);

  // Clean up any playing audio when the bubble unmounts.
  useEffect(() => {
    return () => {
      if (cleanupRef.current) {
        cleanupRef.current();
        cleanupRef.current = null;
      }
    };
  }, []);

  if (message.role === 'system') {
    return (
      <Box sx={{ textAlign: 'center', my: 1 }}>
        <Typography variant="caption" color={APP_COLORS.taupe}>
          {message.content}
        </Typography>
      </Box>
    );
  }

  const authorLabel = isUser ? t('messageBubble.you') : t('messageBubble.agent');

  const handleToggleReadAloud = async () => {
    if (!onReadAloud) return;

    if (isPlaying && cleanupRef.current) {
      cleanupRef.current();
      cleanupRef.current = null;
      setIsPlaying(false);
      return;
    }

    // Avoid duplicating the empathy prefix if it is still part of content.
    const readAloudText = empathyPart ? `${empathyPart} ${mainContent}` : mainContent;

    setIsSynthesizing(true);
    setSynthError(null);
    try {
      const cleanup = await onReadAloud(readAloudText);
      cleanupRef.current = cleanup ?? null;
      setIsPlaying(true);
    } catch (err) {
      void err;
      setSynthError(t('messageBubble.playError'));
    } finally {
      setIsSynthesizing(false);
    }
  };

  const formattedTime = new Intl.DateTimeFormat(i18n.language, {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(message.timestamp));

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: isUser ? 'flex-end' : 'flex-start',
        mb: 2,
      }}
      aria-label={t('messageBubble.messageAriaLabel', { author: authorLabel })}
    >
      <Paper
        elevation={0}
        sx={{
          maxWidth: { xs: '90%', sm: '75%' },
          px: 2.5,
          py: 1.5,
          borderRadius: 3,
          backgroundColor: isUser ? APP_COLORS.darkGreen : '#FFFFFF',
          color: isUser ? '#FFFFFF' : APP_COLORS.darkGreen,
          border: isUser ? 'none' : `1px solid ${APP_COLORS.sage}`,
        }}
      >
        {empathyPart && (
          <Typography
            variant="body2"
            sx={{
              fontWeight: 600,
              color: APP_COLORS.lime,
              mb: 0.5,
            }}
          >
            {empathyPart}
          </Typography>
        )}
        <Typography
          variant="body1"
          sx={{
            whiteSpace: 'pre-wrap',
            lineHeight: 1.5,
            wordBreak: 'break-word',
            overflowWrap: 'break-word',
          }}
        >
          {mainContent}
        </Typography>
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            mt: 0.75,
            gap: 1,
          }}
        >
          <Typography
            variant="caption"
            sx={{
              color: isUser ? 'rgba(255,255,255,0.75)' : APP_COLORS.taupe,
            }}
          >
            {formattedTime}
          </Typography>
          {!isUser && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
              {message.audioBase64 && <AudioPlayer base64Audio={message.audioBase64} />}
              {synthesizeReply && onReadAloud && (
                <IconButton
                  size="small"
                  onClick={handleToggleReadAloud}
                  disabled={isSynthesizing}
                  aria-label={isPlaying ? t('messageBubble.stopReading') : t('messageBubble.readAloud')}
                >
                  {isSynthesizing ? (
                    <CircularProgress size={16} thickness={4} />
                  ) : isPlaying ? (
                    <StopIcon fontSize="small" />
                  ) : (
                    <VolumeUpIcon fontSize="small" />
                  )}
                </IconButton>
              )}
            </Box>
          )}
        </Box>
        {synthError && (
          <Typography variant="caption" color="error" role="alert" aria-live="assertive">
            {synthError}
          </Typography>
        )}
      </Paper>
    </Box>
  );
}
