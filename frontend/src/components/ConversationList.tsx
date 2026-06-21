import { useState } from 'react';
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  IconButton,
  List,
  ListItem,
  ListItemText,
  Skeleton,
  Toolbar,
  Tooltip,
  Typography,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import ChatBubbleOutlineIcon from '@mui/icons-material/ChatBubbleOutline';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import { useTranslation } from 'react-i18next';
import { APP_COLORS } from '../theme';
import type { Conversation } from '../api/types';

interface ConversationListProps {
  conversations: Conversation[];
  selectedId: string | null;
  isLoading: boolean;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onDelete: (id: string) => void;
}

export function ConversationList({
  conversations,
  selectedId,
  isLoading,
  onSelect,
  onCreate,
  onDelete,
}: ConversationListProps) {
  const { t, i18n } = useTranslation();
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);

  const formatRelativeDate = (isoDate: string): string => {
    const date = new Date(isoDate);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffSec = Math.floor(diffMs / 1000);
    const diffMin = Math.floor(diffSec / 60);
    const diffHour = Math.floor(diffMin / 60);
    const diffDay = Math.floor(diffHour / 24);

    if (diffSec < 60) return t('conversationList.relativeTime.justNow');
    if (diffMin < 60) return t('conversationList.relativeTime.minutesAgo', { count: diffMin });
    if (diffHour < 24) return t('conversationList.relativeTime.hoursAgo', { count: diffHour });
    if (diffDay < 7) return t('conversationList.relativeTime.daysAgo', { count: diffDay });
    return date.toLocaleDateString(i18n.language, { month: 'short', day: 'numeric' });
  };

  const getPreview = (conversation: Conversation): string => {
    const lastMessage = [...conversation.messages].reverse()[0];
    if (!lastMessage) return t('conversationList.previewEmpty');
    const preview = lastMessage.content;
    return preview.length > 60 ? `${preview.slice(0, 60)}…` : preview;
  };

  const handleDeleteClick = (event: React.MouseEvent, id: string) => {
    event.stopPropagation();
    setDeleteTarget(id);
  };

  const handleConfirmDelete = () => {
    if (deleteTarget) {
      onDelete(deleteTarget);
    }
    setDeleteTarget(null);
  };

  const handleCancelDelete = () => {
    setDeleteTarget(null);
  };

  const getConversationLabel = (conversation: Conversation): string => {
    const category = conversation.extracted_issue?.category_label ?? t('conversationList.newIssue');
    const updatedAt = formatRelativeDate(conversation.updated_at);
    return t('conversationList.conversationAriaLabel', { category, updatedAt });
  };

  return (
    <Box
      sx={{
        width: { xs: 280, sm: 300 },
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        backgroundColor: '#FFFFFF',
        borderRight: `1px solid ${APP_COLORS.sage}`,
      }}
    >
      <Toolbar
        disableGutters
        sx={{
          px: 2,
          py: 1.5,
          borderBottom: `1px solid ${APP_COLORS.sage}`,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          minHeight: 64,
        }}
      >
        <Typography variant="h6" fontWeight={600}>
          {t('conversationList.title')}
        </Typography>
        <Button
          variant="contained"
          color="primary"
          size="small"
          startIcon={<AddIcon />}
          onClick={onCreate}
          sx={{
            borderRadius: 24,
            textTransform: 'none',
            boxShadow: 'none',
            '&:hover': { boxShadow: 'none' },
          }}
        >
          {t('conversationList.new')}
        </Button>
      </Toolbar>

      <Box sx={{ flex: 1, overflowY: 'auto', px: 1, py: 1 }}>
        {isLoading ? (
          <List disablePadding>
            {Array.from({ length: 6 }).map((_, index) => (
              <ListItem key={index} disablePadding sx={{ py: 1 }}>
                <Skeleton variant="circular" width={40} height={40} sx={{ mr: 1.5 }} />
                <Box sx={{ flex: 1 }}>
                  <Skeleton variant="text" width="70%" />
                  <Skeleton variant="text" width="90%" />
                </Box>
              </ListItem>
            ))}
          </List>
        ) : conversations.length === 0 ? (
          <Box sx={{ textAlign: 'center', mt: 6, px: 2 }}>
            <ChatBubbleOutlineIcon
              sx={{ fontSize: 48, color: APP_COLORS.sage, mb: 1 }}
              aria-hidden="true"
            />
            <Typography variant="body1" fontWeight={600} gutterBottom>
              {t('conversationList.emptyTitle')}
            </Typography>
            <Typography variant="body2" color={APP_COLORS.taupe}>
              {t('conversationList.emptySubtitle')}
            </Typography>
          </Box>
        ) : (
          <List disablePadding>
            {conversations.map((conversation) => {
              const isSelected = conversation.id === selectedId;
              const preview = getPreview(conversation);
              const updatedAt = formatRelativeDate(conversation.updated_at);
              const categoryLabel = conversation.extracted_issue?.category_label
                ? conversation.extracted_issue.category_label.charAt(0).toUpperCase() +
                  conversation.extracted_issue.category_label.slice(1)
                : t('conversationList.newIssue');

              return (
                <ListItem
                  key={conversation.id}
                  disablePadding
                  secondaryAction={
                    <Tooltip title={t('conversationList.deleteTooltip')}>
                      <IconButton
                        edge="end"
                        size="small"
                        onClick={(event) => handleDeleteClick(event, conversation.id)}
                        aria-label={t('conversationList.deleteAriaLabel', { id: conversation.id })}
                        sx={{
                          color: APP_COLORS.taupe,
                          '&:hover': { color: 'error.main' },
                        }}
                      >
                        <DeleteOutlineIcon fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  }
                  sx={{ mb: 0.5 }}
                >
                  <Box
                    onClick={() => onSelect(conversation.id)}
                    role="button"
                    tabIndex={0}
                    aria-label={getConversationLabel(conversation)}
                    aria-current={isSelected ? 'true' : undefined}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        onSelect(conversation.id);
                      }
                    }}
                    sx={{
                      width: '100%',
                      borderRadius: 2,
                      py: 1.5,
                      px: 1.5,
                      display: 'flex',
                      alignItems: 'center',
                      cursor: 'pointer',
                      backgroundColor: isSelected
                        ? APP_COLORS.paleGreen
                        : 'transparent',
                      '&:hover': {
                        backgroundColor: APP_COLORS.paleGreen,
                      },
                      '&:focus-visible': {
                        outline: `2px solid ${APP_COLORS.lime}`,
                        outlineOffset: -2,
                      },
                    }}
                  >
                    <Box
                      sx={{
                        width: 40,
                        height: 40,
                        borderRadius: '50%',
                        backgroundColor: APP_COLORS.sage,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        mr: 1.5,
                        flexShrink: 0,
                      }}
                    >
                      <ChatBubbleOutlineIcon
                        fontSize="small"
                        sx={{ color: APP_COLORS.forestGreen }}
                        aria-hidden="true"
                      />
                    </Box>
                    <ListItemText
                      primary={
                        <Box
                          sx={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            gap: 1,
                            pr: 4, // Make room for the delete button
                          }}
                        >
                          <Typography
                            variant="body2"
                            fontWeight={600}
                            noWrap
                            sx={{ flex: 1 }}
                          >
                            {categoryLabel}
                          </Typography>
                          <Typography
                            variant="caption"
                            color={APP_COLORS.taupe}
                            sx={{ flexShrink: 0 }}
                          >
                            {updatedAt}
                          </Typography>
                        </Box>
                      }
                      secondary={
                        <Typography
                          variant="caption"
                          color={APP_COLORS.taupe}
                          noWrap
                          component="span"
                          display="block"
                        >
                          {preview}
                        </Typography>
                      }
                    />
                  </Box>
                </ListItem>
              );
            })}
          </List>
        )}
      </Box>

      <Dialog
        open={deleteTarget !== null}
        onClose={handleCancelDelete}
        aria-labelledby="delete-dialog-title"
        aria-describedby="delete-dialog-description"
      >
        <DialogTitle id="delete-dialog-title">{t('conversationList.deleteDialog.title')}</DialogTitle>
        <DialogContent>
          <DialogContentText id="delete-dialog-description">
            {t('conversationList.deleteDialog.description')}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleCancelDelete} color="primary">
            {t('conversationList.deleteDialog.cancel')}
          </Button>
          <Button onClick={handleConfirmDelete} color="error" variant="contained">
            {t('conversationList.deleteDialog.delete')}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
