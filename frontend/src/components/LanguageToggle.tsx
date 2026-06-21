import { ToggleButton, ToggleButtonGroup } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';
import { DEFAULT_LANGUAGES } from '../api/types';

interface LanguageToggleProps {
  value: string;
  onChange: (language: string) => void;
  languages?: ReadonlyArray<{ code: string; label: string }>;
}

export function LanguageToggle({
  value,
  onChange,
  languages = DEFAULT_LANGUAGES,
}: LanguageToggleProps) {
  const { t } = useTranslation();

  const getAriaLabel = (code: string): string => {
    switch (code) {
      case 'en':
        return t('languageToggle.enAriaLabel');
      case 'es':
        return t('languageToggle.esAriaLabel');
      default:
        return `${code} language`;
    }
  };

  return (
    <ToggleButtonGroup
      value={value}
      exclusive
      onChange={(_, newValue) => {
        if (newValue) {
          onChange(newValue);
        }
      }}
      size="small"
      aria-label={t('languageToggle.ariaLabel')}
      sx={{
        backgroundColor: 'rgba(255, 255, 255, 0.12)',
        borderRadius: 20,
        padding: 0.5,
        '& .MuiToggleButtonGroup-grouped': {
          border: 0,
          borderRadius: 20,
          px: { xs: 1.5, sm: 2 },
          py: 0.75,
          minWidth: { xs: 44, sm: 48 },
          minHeight: 36,
          color: 'rgba(255, 255, 255, 0.8)',
          fontWeight: 600,
          fontSize: '0.75rem',
          letterSpacing: '0.02em',
          textTransform: 'none',
          '&:hover': {
            backgroundColor: 'rgba(255, 255, 255, 0.16)',
            color: '#FFFFFF',
          },
          '&.Mui-selected': {
            backgroundColor: APP_COLORS.lime,
            color: APP_COLORS.darkGreen,
            '&:hover': {
              backgroundColor: APP_COLORS.limeHover,
            },
          },
        },
      }}
    >
      {languages.map((lang) => (
        <ToggleButton
          key={lang.code}
          value={lang.code}
          aria-label={getAriaLabel(lang.code)}
        >
          {lang.label}
        </ToggleButton>
      ))}
    </ToggleButtonGroup>
  );
}
