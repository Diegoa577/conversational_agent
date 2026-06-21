import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  Divider,
  LinearProgress,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Typography,
} from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import SentimentSatisfiedAltIcon from '@mui/icons-material/SentimentSatisfiedAlt';
import SentimentNeutralIcon from '@mui/icons-material/SentimentNeutral';
import SentimentVeryDissatisfiedIcon from '@mui/icons-material/SentimentVeryDissatisfied';
import { useTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';
import type { Conversation, SendMessageResponse } from '../api/types';

interface ExtractedDataPanelProps {
  lastResponse: SendMessageResponse | null;
  conversation?: Conversation | null;
  isLoading: boolean;
}

const FIELD_KEYS = ['orderNumber', 'category', 'description', 'urgency'] as const;
type FieldKey = (typeof FIELD_KEYS)[number];

const BACKEND_FIELD_KEYS: Record<FieldKey, string> = {
  orderNumber: 'order_number',
  category: 'category',
  description: 'description',
  urgency: 'urgency',
};

const URGENCY_COLORS: Record<string, 'success' | 'warning' | 'error'> = {
  low: 'success',
  medium: 'warning',
  high: 'error',
};

function SentimentChip({ sentiment }: { sentiment: string }) {
  const { t } = useTranslation();
  const normalized = sentiment.toLowerCase();
  let icon = <SentimentNeutralIcon fontSize="small" aria-hidden="true" />;
  let color: 'success' | 'warning' | 'error' | 'default' = 'default';
  let label = sentiment;

  if (normalized === 'frustrated' || normalized === 'angry') {
    icon = <SentimentVeryDissatisfiedIcon fontSize="small" aria-hidden="true" />;
    color = 'error';
    label = t('extractedDataPanel.sentiments.frustrated');
  } else if (normalized === 'happy' || normalized === 'positive') {
    icon = <SentimentSatisfiedAltIcon fontSize="small" aria-hidden="true" />;
    color = 'success';
    label = t('extractedDataPanel.sentiments.positive');
  } else if (normalized === 'neutral') {
    icon = <SentimentNeutralIcon fontSize="small" aria-hidden="true" />;
    color = 'default';
    label = t('extractedDataPanel.sentiments.neutral');
  }

  return <Chip icon={icon} label={label} color={color} size="small" variant="outlined" />;
}

function formatLabel(label: string | null, fallback: string): string {
  if (!label) return fallback;
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function ExtractedDataPanel({
  lastResponse,
  conversation,
  isLoading,
}: ExtractedDataPanelProps) {
  const { t } = useTranslation();
  const activeExtracted = lastResponse?.extracted_issue ?? conversation?.extracted_issue;
  const activeSummary = lastResponse?.summary ?? conversation?.summary;
  const activeIsComplete = lastResponse?.is_complete ?? conversation?.is_complete ?? false;
  const activeFlags = lastResponse
    ? {
        requires_escalation: lastResponse.requires_escalation,
        empathy_injected: Boolean(lastResponse.empathy_message),
      }
    : conversation?.flags;
  const activeSentiment =
    lastResponse?.sentiment ?? activeSummary?.sentiment ?? 'neutral';

  const allFields = ['order_number', 'category', 'description', 'urgency'] as const;
  const missingFields: string[] = activeExtracted
    ? allFields.filter((field) => !activeExtracted[field])
    : lastResponse?.missing_fields ?? [...allFields];
  const isComplete = activeIsComplete;
  const requiresEscalation = activeFlags?.requires_escalation ?? false;
  const sentiment = activeSentiment;

  const completionProgress = ((4 - missingFields.length) / 4) * 100;

  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Typography variant="h6" gutterBottom>
          {t('extractedDataPanel.title')}
        </Typography>

        {isLoading && (
          <LinearProgress
            sx={{ mb: 2 }}
            aria-label={t('extractedDataPanel.updating')}
          />
        )}

        {requiresEscalation && (
          <Alert
            icon={<WarningAmberIcon fontSize="inherit" aria-hidden="true" />}
            severity="error"
            sx={{ mb: 2, borderRadius: 2 }}
          >
            {t('extractedDataPanel.escalation')}
          </Alert>
        )}

        <Box sx={{ mb: 2 }}>
          <Typography variant="subtitle2" color="text.secondary" gutterBottom>
            {t('extractedDataPanel.sentiment')}
          </Typography>
          <SentimentChip sentiment={sentiment} />
        </Box>

        {activeFlags?.empathy_injected && (
          <Alert severity="info" sx={{ mb: 2, borderRadius: 2 }}>
            {t('extractedDataPanel.empathy')}
          </Alert>
        )}

        {activeSummary && activeSummary.key_points.length > 0 && (
          <>
            <Typography variant="subtitle2" color="text.secondary" gutterBottom>
              {t('extractedDataPanel.summary')}
            </Typography>
            <Box component="ul" sx={{ m: 0, pl: 2, mb: 2 }}>
              {activeSummary.key_points.map((point, index) => (
                <Box component="li" key={index}>
                  <Typography variant="body2">{point}</Typography>
                </Box>
              ))}
            </Box>
          </>
        )}

        <Divider sx={{ my: 2 }} />

        <Typography variant="subtitle2" color="text.secondary" gutterBottom>
          {t('extractedDataPanel.extractedInfo')}
        </Typography>

        {activeExtracted ? (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
            <DataRow
              label={t('extractedDataPanel.fields.orderNumber.label')}
              value={activeExtracted.order_number || t('extractedDataPanel.missing')}
            />
            <DataRow
              label={t('extractedDataPanel.fields.category.label')}
              value={formatLabel(
                activeExtracted.category_label,
                t('extractedDataPanel.fields.category.label'),
              )}
            />
            <DataRow
              label={t('extractedDataPanel.fields.description.label')}
              value={activeExtracted.description || t('extractedDataPanel.missing')}
            />
            <Box>
              <Typography variant="caption" color="text.secondary" display="block">
                {t('extractedDataPanel.fields.urgency.label')}
              </Typography>
              <Chip
                label={formatLabel(
                  activeExtracted.urgency_label,
                  activeExtracted.urgency,
                )}
                color={URGENCY_COLORS[activeExtracted.urgency] || 'default'}
                size="small"
              />
            </Box>
          </Box>
        ) : (
          <EmptyState />
        )}

        <Divider sx={{ my: 2 }} />

        <Typography variant="subtitle2" color="text.secondary" gutterBottom>
          {t('extractedDataPanel.completion')}
        </Typography>
        <LinearProgress
          variant="determinate"
          value={completionProgress}
          sx={{
            mb: 1,
            borderRadius: 1,
            backgroundColor: APP_COLORS.sage,
            '& .MuiLinearProgress-bar': {
              backgroundColor: APP_COLORS.lime,
            },
          }}
          aria-label={t('extractedDataPanel.completionAriaLabel', {
            progress: Math.round(completionProgress),
          })}
        />
        <List dense disablePadding>
          {FIELD_KEYS.map((key) => {
            const backendKey = BACKEND_FIELD_KEYS[key];
            const isCollected = !missingFields.includes(backendKey);
            return (
              <ListItem key={key} disableGutters>
                <ListItemIcon sx={{ minWidth: 28 }}>
                  {isCollected ? (
                    <CheckCircleIcon
                      fontSize="small"
                      color="success"
                      aria-hidden="true"
                    />
                  ) : (
                    <RadioButtonUncheckedIcon
                      fontSize="small"
                      color="disabled"
                      aria-hidden="true"
                    />
                  )}
                </ListItemIcon>
                <ListItemText
                  primary={t(`extractedDataPanel.fields.${key}.label`)}
                  primaryTypographyProps={{
                    variant: 'body2',
                    color: isCollected ? 'text.primary' : 'text.disabled',
                  }}
                />
              </ListItem>
            );
          })}
        </List>

        {isComplete && (
          <Alert severity="success" sx={{ mt: 2, borderRadius: 2 }}>
            {t('extractedDataPanel.complete')}
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

function DataRow({ label, value }: { label: string; value: string }) {
  return (
    <Box>
      <Typography variant="caption" color="text.secondary" display="block">
        {label}
      </Typography>
      <Typography variant="body2" fontWeight={500}>
        {value}
      </Typography>
    </Box>
  );
}

function EmptyState() {
  const { t } = useTranslation();
  return (
    <Box sx={{ backgroundColor: APP_COLORS.paleGreen, borderRadius: 2, p: 2, mb: 1 }}>
      <Typography variant="body2" fontWeight={600} gutterBottom>
        {t('extractedDataPanel.empty.title')}
      </Typography>
      <Typography variant="body2" color={APP_COLORS.taupe} gutterBottom>
        {t('extractedDataPanel.empty.subtitle')}
      </Typography>
      <Box component="ul" sx={{ m: 0, pl: 2 }}>
        {FIELD_KEYS.map((key) => (
          <Box component="li" key={key} sx={{ mb: 0.5 }}>
            <Typography variant="caption" component="span" fontWeight={500}>
              {t(`extractedDataPanel.fields.${key}.label`)}
            </Typography>
            <Typography variant="caption" color={APP_COLORS.taupe} component="span" sx={{ ml: 0.5 }}>
              — {t(`extractedDataPanel.fields.${key}.guidance`)}
            </Typography>
          </Box>
        ))}
      </Box>
    </Box>
  );
}
