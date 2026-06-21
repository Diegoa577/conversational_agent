import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Box, Button, Paper, Typography } from '@mui/material';
import { withTranslation, type WithTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';

interface Props extends WithTranslation {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

class ErrorBoundaryBase extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    const { t } = this.props;
    if (this.state.hasError) {
      return (
        <Box
          sx={{
            minHeight: '100vh',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: APP_COLORS.warmWhite,
            px: 2,
          }}
        >
          <Paper
            elevation={0}
            sx={{
              maxWidth: 480,
              width: '100%',
              p: 4,
              borderRadius: 4,
              border: `1px solid ${APP_COLORS.sage}`,
              textAlign: 'center',
            }}
          >
            <Typography variant="h5" gutterBottom>
              {t('errorBoundary.title')}
            </Typography>
            <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
              {t('errorBoundary.message')}
            </Typography>
            {this.state.error?.message && (
              <Typography
                variant="body2"
                component="pre"
                sx={{
                  textAlign: 'left',
                  backgroundColor: APP_COLORS.paleGreen,
                  p: 2,
                  borderRadius: 2,
                  overflow: 'auto',
                  mb: 3,
                  fontFamily: 'monospace',
                }}
              >
                {this.state.error.message}
              </Typography>
            )}
            <Button
              variant="contained"
              color="secondary"
              onClick={this.handleReload}
              aria-label={t('errorBoundary.reload')}
            >
              {t('errorBoundary.reload')}
            </Button>
          </Paper>
        </Box>
      );
    }

    return this.props.children;
  }
}

export const ErrorBoundary = withTranslation()(ErrorBoundaryBase);
