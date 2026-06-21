import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Box,
  Button,
  Container,
  CssBaseline,
  Drawer,
  FormControlLabel,
  Grid2,
  IconButton,
  Paper,
  Switch,
  TextField,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from '@mui/material';
import SendIcon from '@mui/icons-material/Send';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import MenuIcon from '@mui/icons-material/Menu';
import VolumeUpIcon from '@mui/icons-material/VolumeUp';
import VolumeOffIcon from '@mui/icons-material/VolumeOff';
import { ThemeProvider, useTheme } from '@mui/material/styles';
import { useTranslation } from 'react-i18next';
import { theme, APP_COLORS } from '../theme';
import {
  createConversation,
  deleteConversation,
  getBackendErrorMessage,
  getConversation,
  getConversations,
  getLanguages,
  getProviders,
  sendAudioMessage,
  sendMessage,
  synthesizeSpeech,
  updateConversation,
} from '../api/client';
import type {
  AudioMessageResponse,
  Conversation,
  Message,
  ProviderOption,
  SendMessageResponse,
} from '../api/types';
import { DEFAULT_LANGUAGES } from '../api/types';
import { LANGUAGE_STORAGE_KEY, resolveUiLanguage } from '../i18n';
import { AudioRecorder } from './AudioRecorder';
import { MessageBubble } from './MessageBubble';
import { ExtractedDataPanel } from './ExtractedDataPanel';
import { LanguageToggle } from './LanguageToggle';
import { ProviderModelSelector } from './ProviderModelSelector';
import { TypingIndicator } from './TypingIndicator';
import { ConversationList } from './ConversationList';

type AssistantResponse = SendMessageResponse | AudioMessageResponse;

function buildAssistantMessage(response: AssistantResponse): Message {
  const base: Message = {
    id: crypto.randomUUID(),
    role: 'assistant',
    content: response.reply,
    timestamp: new Date().toISOString(),
    empathyMessage: response.empathy_message ?? undefined,
  };
  if ('reply_audio' in response && response.reply_audio) {
    base.audioBase64 = response.reply_audio;
  }
  return base;
}

function mergeResponseIntoConversation(
  conversation: Conversation,
  response: AssistantResponse,
  messages: Message[],
  options?: { removeId?: string; addMessages?: Message[] },
): Conversation {
  let updatedMessages = messages;
  if (options?.removeId) {
    updatedMessages = updatedMessages.filter((m) => m.id !== options.removeId);
  }
  if (options?.addMessages) {
    updatedMessages = [...updatedMessages, ...options.addMessages];
  }

  return {
    ...conversation,
    messages: updatedMessages,
    extracted_issue: response.extracted_issue ?? conversation.extracted_issue,
    summary: response.summary ?? conversation.summary,
    is_complete: response.is_complete,
    flags: {
      requires_escalation: response.requires_escalation,
      empathy_injected:
        Boolean(response.empathy_message) || conversation.flags.empathy_injected,
    },
    language: response.language,
    updated_at: new Date().toISOString(),
  };
}

function getStoredUiLanguage(): string {
  try {
    const stored = localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (stored && DEFAULT_LANGUAGES.some((l) => l.code === stored)) {
      return stored;
    }
  } catch {
    // localStorage may be unavailable in some environments.
  }
  // Default to English on first visit; users can still switch to Spanish.
  return 'en';
}

function setStoredUiLanguage(value: string): void {
  try {
    localStorage.setItem(LANGUAGE_STORAGE_KEY, value);
  } catch {
    // Ignore storage errors.
  }
}

export function ChatPage() {
  const { t, i18n } = useTranslation();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversation, setActiveConversation] = useState<Conversation | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingConversations, setIsLoadingConversations] = useState(true);
  const [lastResponse, setLastResponse] = useState<SendMessageResponse | null>(null);
  const [uiLanguage, setUiLanguage] = useState(() => getStoredUiLanguage());
  const [error, setError] = useState<string | null>(null);

  const [providers, setProviders] = useState<ProviderOption[]>([]);
  const [selectedProvider, setSelectedProvider] = useState('');
  const [selectedModel, setSelectedModel] = useState('');
  const [isLoadingProviders, setIsLoadingProviders] = useState(true);
  const [providersError, setProvidersError] = useState<string | null>(null);
  const [listOpen, setListOpen] = useState(false);
  const [synthesizeReply, setSynthesizeReply] = useState(true);
  const [languages, setLanguages] = useState<ReadonlyArray<{ code: string; label: string }>>(
    DEFAULT_LANGUAGES,
  );

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const isCreatingRef = useRef(false);
  const isSendingRef = useRef(false);
  const sendAbortControllerRef = useRef<AbortController | null>(null);
  const muiTheme = useTheme();
  const isMobile = useMediaQuery(muiTheme.breakpoints.down('md'));

  const visibleMessages = useMemo(
    () => activeConversation?.messages.filter((m) => m.role !== 'system') ?? [],
    [activeConversation],
  );

  // Initialize i18n from stored UI language preference on first mount.
  useEffect(() => {
    const resolved = resolveUiLanguage(uiLanguage);
    if (i18n.language !== resolved) {
      i18n.changeLanguage(resolved);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Keep HTML lang attribute in sync with the active UI language.
  useEffect(() => {
    document.documentElement.lang = i18n.language;
  }, [i18n.language]);

  // Initial load: providers and conversation list.
  useEffect(() => {
    const abortController = new AbortController();
    async function init() {
      try {
        const [conversationList, catalog, languageCodes] = await Promise.all([
          getConversations({ signal: abortController.signal }),
          getProviders({ signal: abortController.signal }),
          getLanguages({ signal: abortController.signal }),
        ]);
        const languageList =
          languageCodes.length > 0
            ? languageCodes.map((code) => {
                const known = DEFAULT_LANGUAGES.find((l) => l.code === code);
                return known ?? { code, label: code.toUpperCase() };
              })
            : DEFAULT_LANGUAGES;
        setLanguages(languageList);
        if (abortController.signal.aborted) {
          return;
        }
        setConversations(conversationList);
        setProviders(catalog.providers);
        if (catalog.providers.length > 0) {
          const firstProvider = catalog.providers[0];
          setSelectedProvider(firstProvider.id);
          setSelectedModel(firstProvider.models[0]?.id ?? '');
        } else {
          setProvidersError(t('chatPage.errors.noProviders'));
        }
      } catch (err) {
        if (abortController.signal.aborted) {
          return;
        }
        setError(getBackendErrorMessage(err, t('chatPage.errors.loadConversations')));
      } finally {
        if (!abortController.signal.aborted) {
          setIsLoadingConversations(false);
          setIsLoadingProviders(false);
        }
      }
    }
    init();
    return () => {
      abortController.abort();
    };
  }, [t]);

  // Abort in-flight send operations when the component unmounts.
  useEffect(() => {
    return () => {
      sendAbortControllerRef.current?.abort();
    };
  }, []);

  const scrollToBottom = (behavior: ScrollBehavior = 'smooth') => {
    const container = messagesContainerRef.current;
    if (!container) return;
    const prefersReducedMotion = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches;
    const maxScroll = container.scrollHeight - container.clientHeight;
    if (prefersReducedMotion) {
      container.scrollTop = maxScroll;
      return;
    }
    container.scrollTo({ top: maxScroll, behavior });
  };

  const shouldScrollOnNextUpdateRef = useRef(false);

  useEffect(() => {
    if (shouldScrollOnNextUpdateRef.current) {
      shouldScrollOnNextUpdateRef.current = false;
      scrollToBottom();
    }
  }, [visibleMessages, isLoading]);

  const activateConversation = (conversation: Conversation) => {
    setActiveConversation(conversation);
    setConversationId(conversation.id);
    setLastResponse(null);
    setInput('');
    setError(null);
  };

  const handleStartNew = async () => {
    if (isCreatingRef.current || isLoading) return;
    isCreatingRef.current = true;
    setIsLoading(true);
    setError(null);
    setLastResponse(null);
    // Cancel any in-flight message send before switching to the new conversation
    // so its response does not get merged into the newly created one.
    sendAbortControllerRef.current?.abort();
    sendAbortControllerRef.current = null;
    try {
      const conversation = await createConversation();
      setConversations((prev) => {
        // Avoid duplicate entries if the same conversation somehow already exists.
        if (prev.some((c) => c.id === conversation.id)) {
          return prev;
        }
        return [conversation, ...prev];
      });
      activateConversation(conversation);
      if (isMobile) {
        setListOpen(false);
      }
    } catch (err) {
      setError(getBackendErrorMessage(err, t('chatPage.errors.startConversation')));
    } finally {
      isCreatingRef.current = false;
      setIsLoading(false);
    }
  };

  const handleSelectConversation = async (id: string) => {
    if (id === conversationId) {
      if (isMobile) setListOpen(false);
      return;
    }
    // Cancel any in-flight send before switching conversations.
    sendAbortControllerRef.current?.abort();
    sendAbortControllerRef.current = null;
    setIsLoading(true);
    setError(null);
    try {
      const conversation = await getConversation(id);
      activateConversation(conversation);
      if (isMobile) {
        setListOpen(false);
      }
    } catch (err) {
      setError(getBackendErrorMessage(err, t('chatPage.errors.loadConversation')));
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (id === conversationId) {
        setActiveConversation(null);
        setConversationId(null);
        setLastResponse(null);
      }
    } catch (err) {
      setError(getBackendErrorMessage(err, t('chatPage.errors.deleteConversation')));
    }
  };

  const refreshConversationInList = (updated: Conversation) => {
    setConversations((prev) =>
      prev
        .map((c) => (c.id === updated.id ? updated : c))
        .sort(
          (a, b) =>
            new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
        ),
    );
  };

  const handleSend = async () => {
    if (!input.trim() || !conversationId || isSendingRef.current || isLoading) return;
    if (!selectedProvider || !selectedModel) {
      setError(t('chatPage.errors.selectProvider'));
      return;
    }

    const userContent = input.trim();
    setInput('');
    setError(null);
    setIsLoading(true);
    isSendingRef.current = true;
    sendAbortControllerRef.current?.abort();
    const abortController = new AbortController();
    sendAbortControllerRef.current = abortController;

    const optimisticUserMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: userContent,
      timestamp: new Date().toISOString(),
    };

    setActiveConversation((prev) =>
      prev
        ? { ...prev, messages: [...prev.messages, optimisticUserMessage] }
        : prev,
    );
    shouldScrollOnNextUpdateRef.current = true;

    try {
      const payload = {
        content: userContent,
        provider: selectedProvider,
        model: selectedModel,
        language: uiLanguage,
      };
      const response = await sendMessage(conversationId, payload, {
        signal: abortController.signal,
      });
      setLastResponse(response);

      setActiveConversation((prev) => {
        // If the user switched conversations while this send was in flight,
        // do not merge the response into the wrong conversation.
        if (!prev || prev.id !== conversationId) return prev;
        const updated = mergeResponseIntoConversation(prev, response, prev.messages, {
          // The user's message was already added optimistically above.
          addMessages: [buildAssistantMessage(response)],
        });
        refreshConversationInList(updated);
        return updated;
      });
    } catch (err) {
      if (abortController.signal.aborted) {
        return;
      }
      setError(getBackendErrorMessage(err, t('chatPage.errors.sendMessage')));
      // Restore the user's message in the input so they can retry easily.
      setInput(userContent);
    } finally {
      isSendingRef.current = false;
      setIsLoading(false);
      if (sendAbortControllerRef.current === abortController) {
        sendAbortControllerRef.current = null;
      }
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.repeat) {
      event.preventDefault();
      handleSend();
    }
  };

  const handleAudioMessage = async (audioBlob: Blob) => {
    if (!conversationId || isSendingRef.current || isLoading) {
      return;
    }
    if (!selectedProvider || !selectedModel) {
      setError(t('chatPage.errors.selectProvider'));
      return;
    }

    setError(null);
    setIsLoading(true);
    isSendingRef.current = true;
    sendAbortControllerRef.current?.abort();
    const abortController = new AbortController();
    sendAbortControllerRef.current = abortController;

    // Show a placeholder user message while transcribing.
    const placeholderUserMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: t('chatPage.voiceMessagePlaceholder'),
      timestamp: new Date().toISOString(),
    };

    setActiveConversation((prev) =>
      prev
        ? { ...prev, messages: [...prev.messages, placeholderUserMessage] }
        : prev,
    );

    try {
      const response: AudioMessageResponse = await sendAudioMessage(conversationId, {
        audio: audioBlob,
        provider: selectedProvider,
        model: selectedModel,
        language: uiLanguage,
        synthesize_reply: synthesizeReply,
      }, { signal: abortController.signal });

      setLastResponse(response);

      const transcribedUserMessage: Message = {
        id: crypto.randomUUID(),
        role: 'user',
        content: response.transcription,
        timestamp: new Date().toISOString(),
      };

      setActiveConversation((prev) => {
        // If the user switched conversations while this audio send was in flight,
        // do not merge the response into the wrong conversation.
        if (!prev || prev.id !== conversationId) return prev;
        const updated = mergeResponseIntoConversation(prev, response, prev.messages, {
          removeId: placeholderUserMessage.id,
          addMessages: [transcribedUserMessage, buildAssistantMessage(response)],
        });
        refreshConversationInList(updated);
        return updated;
      });
    } catch (err) {
      if (abortController.signal.aborted) {
        return;
      }
      setError(getBackendErrorMessage(err, t('chatPage.errors.audioMessage')));
      // Remove the placeholder by its stable id.
      setActiveConversation((prev) =>
        prev
          ? {
              ...prev,
              messages: prev.messages.filter((m) => m.id !== placeholderUserMessage.id),
            }
          : prev,
      );
    } finally {
      isSendingRef.current = false;
      setIsLoading(false);
      if (sendAbortControllerRef.current === abortController) {
        sendAbortControllerRef.current = null;
      }
    }
  };

  const handleLanguageChange = async (newLanguage: string) => {
    setUiLanguage(newLanguage);
    setStoredUiLanguage(newLanguage);
    const resolved = resolveUiLanguage(newLanguage);
    await i18n.changeLanguage(resolved);

    if (!conversationId) {
      return;
    }
    try {
      const updated = await updateConversation(conversationId, { language: newLanguage });
      setActiveConversation(updated);
      refreshConversationInList(updated);
    } catch (err) {
      setError(getBackendErrorMessage(err, t('chatPage.errors.updateLanguage')));
    }
  };

  const handleReadAloud = async (text: string) => {
    const lang = activeConversation?.language || i18n.language || 'en';
    const audioBlob = await synthesizeSpeech({ text, language: lang });
    const url = URL.createObjectURL(audioBlob);
    const audio = new Audio(url);
    audio.onended = () => {
      URL.revokeObjectURL(url);
    };
    await audio.play();
    // Return a cleanup function so MessageBubble can stop the audio on unmount.
    return () => {
      audio.pause();
      audio.currentTime = 0;
      URL.revokeObjectURL(url);
    };
  };

  const conversationList = (
    <ConversationList
      conversations={conversations}
      selectedId={conversationId}
      isLoading={isLoadingConversations}
      onSelect={handleSelectConversation}
      onCreate={handleStartNew}
      onDelete={handleDeleteConversation}
    />
  );

  const renderChatArea = () => (
    <Paper
      elevation={0}
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        borderRadius: 4,
        border: `1px solid ${APP_COLORS.sage}`,
        overflow: 'hidden',
        backgroundColor: '#FFFFFF',
      }}
    >
      <Box
        sx={{
          px: { xs: 2, sm: 3 },
          py: 1.5,
          borderBottom: `1px solid ${APP_COLORS.sage}`,
          backgroundColor: APP_COLORS.paleGreen,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 2,
          flexWrap: 'wrap',
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <SmartToyIcon sx={{ color: APP_COLORS.forestGreen }} aria-hidden="true" />
          <Typography variant="subtitle2" fontWeight={600}>
            {activeConversation ? t('chatPage.supportChat') : t('chatPage.welcome')}
          </Typography>
        </Box>
        <ProviderModelSelector
          providers={providers}
          provider={selectedProvider}
          model={selectedModel}
          onProviderChange={setSelectedProvider}
          onModelChange={setSelectedModel}
          disabled={isLoadingProviders || providers.length === 0}
          isLoading={isLoadingProviders}
        />
      </Box>

      <Box
        ref={messagesContainerRef}
        sx={{
          flex: 1,
          overflowY: 'auto',
          p: 3,
          display: 'flex',
          flexDirection: 'column',
          overflowAnchor: 'none',
        }}
        role="log"
        aria-live="polite"
        aria-label={t('chatPage.conversationMessages')}
      >
        {!activeConversation && !error && !providersError && (
          <Box sx={{ textAlign: 'center', mt: 'auto', mb: 'auto' }}>
            <Typography variant="h5" gutterBottom>
              {t('chatPage.welcomeTitle')}
            </Typography>
            <Typography variant="body1" color={APP_COLORS.taupe} sx={{ mb: 3 }}>
              {t('chatPage.welcomeSubtitle')}
            </Typography>
            <Button
              variant="contained"
              color="primary"
              size="large"
              onClick={handleStartNew}
              disabled={isLoading}
              sx={{ borderRadius: 24, textTransform: 'none' }}
            >
              {t('chatPage.startConversation')}
            </Button>
          </Box>
        )}

        {activeConversation && visibleMessages.length === 0 && !error && !providersError && (
          <Box sx={{ textAlign: 'center', mt: 'auto', mb: 'auto' }}>
            <Typography variant="h5" gutterBottom>
              {t('chatPage.emptyChatTitle')}
            </Typography>
            <Typography variant="body1" color={APP_COLORS.taupe}>
              {t('chatPage.emptyChatSubtitle')}
            </Typography>
          </Box>
        )}

        {visibleMessages.map((message, index) => (
          <MessageBubble
            key={message.id || `${message.role}-${message.timestamp}-${index}`}
            message={message}
            synthesizeReply={synthesizeReply}
            onReadAloud={
              message.role === 'assistant' && synthesizeReply
                ? (text) => handleReadAloud(text)
                : undefined
            }
          />
        ))}

        {isLoading && <TypingIndicator />}

        {(error || providersError) && (
          <Box sx={{ textAlign: 'center', my: 2 }} role="alert" aria-live="assertive">
            <Typography variant="body2" color="error">
              {error || providersError}
            </Typography>
            <Button
              size="small"
              onClick={() => {
                setError(null);
                setProvidersError(null);
              }}
              sx={{ mt: 1 }}
            >
              {t('chatPage.dismiss')}
            </Button>
          </Box>
        )}

        <div ref={messagesEndRef} />
      </Box>

      <Box
        sx={{
          p: 2,
          borderTop: `1px solid ${APP_COLORS.sage}`,
          backgroundColor: APP_COLORS.paleGreen,
        }}
      >
        <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'flex-end' }}>
          <TextField
            fullWidth
            multiline
            maxRows={4}
            label={t('chatPage.messageLabel')}
            placeholder={
              activeConversation
                ? t('chatPage.messagePlaceholder')
                : t('chatPage.disabledPlaceholder')
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading || !activeConversation || providers.length === 0}
            slotProps={{
              input: {
                sx: {
                  backgroundColor: '#FFFFFF',
                  '& fieldset': {
                    borderColor: APP_COLORS.sage,
                  },
                },
              },
            }}
          />
          <AudioRecorder
            onRecordingComplete={handleAudioMessage}
            disabled={isLoading || !activeConversation || providers.length === 0}
          />
          <IconButton
            color="secondary"
            onClick={handleSend}
            disabled={
              isLoading ||
              !input.trim() ||
              !activeConversation ||
              providers.length === 0
            }
            aria-label={t('chatPage.sendAriaLabel')}
            sx={{
              backgroundColor: APP_COLORS.lime,
              color: APP_COLORS.darkGreen,
              width: 48,
              height: 48,
              flexShrink: 0,
              '&:hover': {
                backgroundColor: APP_COLORS.limeHover,
              },
              '&.Mui-disabled': {
                backgroundColor: APP_COLORS.sage,
                color: APP_COLORS.taupe,
              },
            }}
          >
            <SendIcon />
          </IconButton>
        </Box>
        <Box sx={{ mt: 1, display: 'flex', alignItems: 'center' }}>
          <FormControlLabel
            control={
              <Switch
                checked={synthesizeReply}
                onChange={(e) => setSynthesizeReply(e.target.checked)}
                inputProps={{ 'aria-label': t('chatPage.synthesizeVoice') }}
                size="small"
              />
            }
            label={
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                {synthesizeReply ? (
                  <VolumeUpIcon fontSize="small" color="action" />
                ) : (
                  <VolumeOffIcon fontSize="small" color="action" />
                )}
                <Typography variant="caption" color="text.secondary">
                  {t('chatPage.synthesizeVoice')}
                </Typography>
              </Box>
            }
          />
        </Box>
      </Box>
    </Paper>
  );

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box
        sx={{
          minHeight: '100vh',
          backgroundColor: APP_COLORS.warmWhite,
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <Paper
          elevation={0}
          sx={{
            position: 'sticky',
            top: 0,
            zIndex: 10,
            backgroundColor: APP_COLORS.darkGreen,
            color: '#FFFFFF',
            borderRadius: 0,
          }}
        >
          <Container maxWidth="xl">
            <Toolbar disableGutters sx={{ justifyContent: 'space-between', gap: 2 }}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                {isMobile && (
                  <Tooltip title={t('chatPage.openConversations')}>
                    <IconButton
                      onClick={() => setListOpen(true)}
                      sx={{ color: '#FFFFFF' }}
                      aria-label={t('chatPage.openConversations')}
                    >
                      <MenuIcon />
                    </IconButton>
                  </Tooltip>
                )}
                <SmartToyIcon sx={{ color: APP_COLORS.lime }} aria-hidden="true" />
                <Typography variant="h6" color="#FFFFFF">
                  {t('app.title')}
                </Typography>
              </Box>

              <Box sx={{ display: 'flex', alignItems: 'center', gap: { xs: 1, sm: 2 } }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <Typography
                    variant="body2"
                    sx={{ color: 'rgba(255,255,255,0.8)', display: { xs: 'none', sm: 'block' } }}
                  >
                    {t('chatPage.language')}:
                  </Typography>
                  <LanguageToggle value={uiLanguage} onChange={handleLanguageChange} languages={languages} />
                </Box>
              </Box>
            </Toolbar>
          </Container>
        </Paper>

        <Drawer
          anchor="left"
          open={listOpen}
          onClose={() => setListOpen(false)}
          aria-label={t('chatPage.openConversations')}
        >
          {conversationList}
        </Drawer>

        <Box sx={{ flex: 1, display: 'flex', overflow: 'hidden' }}>
          {!isMobile && conversationList}

          <Container
            maxWidth="xl"
            sx={{
              flex: 1,
              py: 3,
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            <Grid2
              container
              spacing={3}
              sx={{
                flex: 1,
                minHeight: { md: 'calc(100vh - 140px)' },
                alignItems: 'stretch',
              }}
            >
              <Grid2
                size={{ xs: 12, md: 8 }}
                sx={{ display: 'flex', flexDirection: 'column', minHeight: 0 }}
              >
                {renderChatArea()}
              </Grid2>

              <Grid2 size={{ xs: 12, md: 4 }}>
                <Box sx={{ position: { md: 'sticky' }, top: 88 }}>
                  <ExtractedDataPanel
                    lastResponse={lastResponse}
                    conversation={activeConversation}
                    isLoading={isLoading}
                  />
                </Box>
              </Grid2>
            </Grid2>
          </Container>
        </Box>
      </Box>
    </ThemeProvider>
  );
}
