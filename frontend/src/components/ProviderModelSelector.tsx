import {
  Box,
  CircularProgress,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  type SelectChangeEvent,
  Typography,
} from '@mui/material';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import { useTranslation } from 'react-i18next';
import type { ProviderOption } from '../api/types';
import { APP_COLORS } from '../theme';

interface ProviderModelSelectorProps {
  providers: ProviderOption[];
  provider: string;
  model: string;
  onProviderChange: (provider: string) => void;
  onModelChange: (model: string) => void;
  disabled?: boolean;
  isLoading?: boolean;
  label?: string;
}

export function ProviderModelSelector({
  providers,
  provider,
  model,
  onProviderChange,
  onModelChange,
  disabled = false,
  isLoading = false,
  label,
}: ProviderModelSelectorProps) {
  const { t } = useTranslation();
  const selectedProvider = providers.find((p) => p.id === provider) ?? providers[0];
  const models = selectedProvider?.models ?? [];

  const handleProviderChange = (event: SelectChangeEvent<string>) => {
    const newProviderId = event.target.value;
    onProviderChange(newProviderId);
    const newProvider = providers.find((p) => p.id === newProviderId);
    if (newProvider && newProvider.models.length > 0) {
      onModelChange(newProvider.models[0].id);
    }
  };

  const handleModelChange = (event: SelectChangeEvent<string>) => {
    onModelChange(event.target.value);
  };

  if (providers.length === 0) {
    return null;
  }

  const showProvider = providers.length > 1;
  const isDisabled = disabled || isLoading || models.length === 0;
  const displayLabel = label ?? t('providerModelSelector.label');

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1.5,
        flexWrap: 'wrap',
        justifyContent: 'flex-end',
      }}
      aria-busy={isLoading}
      aria-label={t('providerModelSelector.ariaLabel')}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
        <SmartToyIcon
          fontSize="small"
          sx={{ color: APP_COLORS.forestGreen }}
          aria-hidden="true"
        />
        <Typography
          variant="caption"
          sx={{
            color: APP_COLORS.taupe,
            fontWeight: 600,
            textTransform: 'uppercase',
            letterSpacing: '0.04em',
            display: { xs: 'none', sm: 'block' },
          }}
        >
          {displayLabel}
        </Typography>
      </Box>

      {isLoading && (
        <CircularProgress
          size={18}
          sx={{ color: APP_COLORS.forestGreen }}
          aria-hidden="true"
        />
      )}

      {showProvider ? (
        <FormControl size="small" sx={{ minWidth: 100 }} disabled={disabled || isLoading}>
          <InputLabel id="provider-select-label">{t('providerModelSelector.service')}</InputLabel>
          <Select
            labelId="provider-select-label"
            value={provider}
            label={t('providerModelSelector.service')}
            onChange={handleProviderChange}
            sx={{
              borderRadius: 20,
              backgroundColor: '#FFFFFF',
              fontSize: '0.875rem',
              '& .MuiOutlinedInput-notchedOutline': {
                borderColor: APP_COLORS.sage,
              },
              '&:hover .MuiOutlinedInput-notchedOutline': {
                borderColor: APP_COLORS.mutedGreen,
              },
              '&.Mui-focused .MuiOutlinedInput-notchedOutline': {
                borderColor: APP_COLORS.darkGreen,
              },
            }}
          >
            {providers.map((p) => (
              <MenuItem key={p.id} value={p.id}>
                {p.name}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      ) : (
        selectedProvider && (
          <Typography
            variant="caption"
            sx={{
              color: APP_COLORS.taupe,
              fontWeight: 600,
              display: { xs: 'none', sm: 'block' },
            }}
          >
            {selectedProvider.name}
          </Typography>
        )
      )}

      <FormControl size="small" sx={{ minWidth: 140 }} disabled={isDisabled}>
        <InputLabel id="model-select-label">{t('providerModelSelector.model')}</InputLabel>
        <Select
          labelId="model-select-label"
          value={model}
          label={t('providerModelSelector.model')}
          onChange={handleModelChange}
          sx={{
            borderRadius: 20,
            backgroundColor: '#FFFFFF',
            fontSize: '0.875rem',
            '& .MuiOutlinedInput-notchedOutline': {
              borderColor: APP_COLORS.sage,
            },
            '&:hover .MuiOutlinedInput-notchedOutline': {
              borderColor: APP_COLORS.mutedGreen,
            },
            '&.Mui-focused .MuiOutlinedInput-notchedOutline': {
              borderColor: APP_COLORS.darkGreen,
            },
          }}
        >
          {models.map((m) => (
            <MenuItem key={m.id} value={m.id}>
              {m.name}
            </MenuItem>
          ))}
        </Select>
      </FormControl>
    </Box>
  );
}
