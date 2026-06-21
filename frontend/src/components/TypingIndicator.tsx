import { Box, Paper } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';

export function TypingIndicator() {
  const { t } = useTranslation();

  return (
    <Box sx={{ display: 'flex', justifyContent: 'flex-start', mb: 2 }}>
      <Paper
        elevation={0}
        sx={{
          px: 2.5,
          py: 1.5,
          borderRadius: 3,
          backgroundColor: '#FFFFFF',
          border: `1px solid ${APP_COLORS.sage}`,
          display: 'flex',
          alignItems: 'center',
          gap: 0.75,
        }}
        aria-label={t('typingIndicator.ariaLabel')}
      >
        {[0, 1, 2].map((i) => (
          <Box
            key={i}
            sx={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              backgroundColor: APP_COLORS.taupe,
              animation: 'typingBounce 1.4s infinite ease-in-out both',
              animationDelay: `${i * 0.16}s`,
              '@media (prefers-reduced-motion: reduce)': {
                animation: 'none',
              },
            }}
          />
        ))}
      </Paper>
      <style>{`
        @keyframes typingBounce {
          0%, 80%, 100% { transform: scale(0.6); opacity: 0.5; }
          40% { transform: scale(1); opacity: 1; }
        }
      `}</style>
    </Box>
  );
}
