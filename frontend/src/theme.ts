import { createTheme, responsiveFontSizes } from '@mui/material/styles';

// App brand colors
export const APP_COLORS = {
  lime: '#97FF48',
  limeHover: '#86E040',
  darkGreen: '#20271A',
  forestGreen: '#343F2B',
  warmWhite: '#F6F3EC',
  paleGreen: '#F5FFEE',
  sage: '#DAE3D3',
  softGreen: '#A9DCA7',
  mutedGreen: '#9AD0A2',
  taupe: '#6B6558',
  lightGray: '#DBDFE1',
} as const;

let baseTheme = createTheme({
  palette: {
    mode: 'light',
    background: {
      default: APP_COLORS.warmWhite,
      paper: '#FFFFFF',
    },
    primary: {
      main: APP_COLORS.darkGreen,
      contrastText: APP_COLORS.lime,
    },
    secondary: {
      main: APP_COLORS.lime,
      contrastText: APP_COLORS.darkGreen,
    },
    success: {
      main: APP_COLORS.softGreen,
      dark: '#2E7D32',
      light: APP_COLORS.paleGreen,
      contrastText: APP_COLORS.darkGreen,
    },
    warning: {
      main: '#F5A623',
      contrastText: APP_COLORS.darkGreen,
    },
    error: {
      main: '#D32F2F',
      contrastText: '#FFFFFF',
    },
    text: {
      primary: APP_COLORS.darkGreen,
      secondary: APP_COLORS.forestGreen,
    },
    divider: APP_COLORS.sage,
  },
  typography: {
    fontFamily: '"Inter", "Helvetica", "Arial", sans-serif',
    h1: { fontWeight: 700, letterSpacing: '-0.03em' },
    h2: { fontWeight: 700, letterSpacing: '-0.02em' },
    h3: { fontWeight: 600, letterSpacing: '-0.01em' },
    h4: { fontWeight: 600 },
    h5: { fontWeight: 600 },
    h6: { fontWeight: 600 },
    button: { fontWeight: 600, textTransform: 'none' },
  },
  shape: {
    borderRadius: 12,
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: {
          backgroundColor: APP_COLORS.warmWhite,
        },
      },
    },
    MuiButtonBase: {
      defaultProps: {
        disableRipple: false,
      },
      styleOverrides: {
        root: {
          '&:focus-visible': {
            outline: `2px solid ${APP_COLORS.lime}`,
            outlineOffset: 2,
          },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: 24,
          minHeight: 44,
          paddingLeft: 20,
          paddingRight: 20,
        },
        containedSecondary: {
          color: APP_COLORS.darkGreen,
          '&:hover': {
            backgroundColor: APP_COLORS.limeHover,
          },
        },
      },
    },
    MuiIconButton: {
      styleOverrides: {
        root: {
          minHeight: 44,
          minWidth: 44,
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: 24,
          backgroundColor: '#FFFFFF',
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 16,
          boxShadow: '0 2px 12px rgba(32, 39, 26, 0.06)',
          border: `1px solid ${APP_COLORS.sage}`,
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          fontWeight: 500,
        },
      },
    },
  },
});

baseTheme = responsiveFontSizes(baseTheme);

export const theme = baseTheme;
