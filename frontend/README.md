# Conversational Agent Frontend

React + TypeScript + Vite + Material UI frontend for the intelligent customer-support agent.

## Overview

This is the web interface for the conversational AI assignment. It lets users:

- Start and manage support conversations.
- Chat by text or voice (STT/TTS).
- Select the LLM provider and model.
- See live extracted issue data (order number, category, description, urgency).
- View sentiment, escalation flags, and conversation summaries.
- Switch between English (`EN`) and Spanish (`ES`) language modes.

## Technology stack

- **React 19** with functional components and hooks.
- **TypeScript** with strict settings.
- **Vite 8** for fast dev builds and HMR.
- **Material UI v6** for accessible, responsive components.
- **Axios** for API communication.
- **ESLint** with TypeScript, React, Hooks, Refresh, and jsx-a11y rules.

## Project structure

```
frontend/
├── src/
│   ├── api/
│   │   ├── client.ts          # Axios client and API helpers
│   │   └── types.ts           # Shared TypeScript DTOs
│   ├── components/
│   │   ├── ChatPage.tsx       # Main orchestrator (state, messages, settings)
│   │   ├── ConversationList.tsx # Sidebar conversation list
│   │   ├── MessageBubble.tsx  # Individual message rendering
│   │   ├── ExtractedDataPanel.tsx # Live ticket summary panel
│   │   ├── AudioRecorder.tsx  # Voice input button
│   │   ├── AudioPlayer.tsx    # Base64 audio playback
│   │   ├── LanguageToggle.tsx # Language selector
│   │   ├── ProviderModelSelector.tsx # LLM provider/model picker
│   │   ├── TypingIndicator.tsx # Animated loading dots
│   │   └── ErrorBoundary.tsx  # Global render error handler
│   ├── theme.ts               # MUI theme and color tokens
│   ├── index.css              # Global styles and accessibility resets
│   ├── App.tsx                # Root component
│   └── main.tsx               # Entry point
├── index.html                 # HTML shell
├── vite.config.ts             # Vite config + dev proxy
├── eslint.config.js           # ESLint flat config
└── tsconfig*.json             # TypeScript project references
```

## Setup

```bash
cd conversational_agent/frontend
npm install
```

> The project was recently downgraded from ESLint 10 to ESLint 9 to ensure full compatibility with `eslint-plugin-react` and `eslint-plugin-jsx-a11y`. If you encounter peer-dependency warnings, run `npm install --legacy-peer-deps`.

## Development

Start the dev server (proxies API calls to `http://localhost:8000`):

```bash
npm run dev
```

The app will be available at `http://localhost:5173`.

## Production build

```bash
npm run build
```

Static files are emitted to `dist/`. The FastAPI backend serves these files when running the full Docker Compose stack.

## Lint

```bash
npm run lint
```

## Architecture decisions

- **Single source of truth for messages**: `ChatPage` stores the active conversation and derives the visible message list from `activeConversation.messages`. This removes the previous split state between `messages` and `activeConversation.messages`.
- **Backend-driven languages**: `LanguageToggle` fetches supported languages from `GET /languages` (`en`, `es`) and renders them as `EN`/`ES` toggles. The backend still auto-detects language when the API request omits an explicit `language` value.
- **Backend-driven labels**: Category and urgency labels come from the backend (`category_label`, `urgency_label`) instead of being hardcoded in the frontend.
- **Shared DTOs**: Frontend TypeScript interfaces mirror the backend Pydantic schemas in `src/api/types.ts`.
- **API layer abstraction**: All HTTP calls live in `src/api/client.ts`, with typed errors normalized via `getBackendErrorMessage`.
- **Cancellation**: API calls that trigger LLM work accept an `AbortSignal` so the UI can cancel stale requests when switching conversations.
- **Accessibility first**: Buttons are never nested, focus states are visible, `aria-live` regions announce errors, and the delete action uses a real MUI `Dialog` instead of `window.confirm`.

## Environment variables

- `VITE_API_URL` — optional explicit backend URL. If omitted, the Vite dev proxy or FastAPI static server is used.

## Connection to backend

The frontend expects the backend to expose the API documented in the root `README.md`. Key endpoints consumed:

- `GET /providers` — available LLM providers and models.
- `GET /conversations` — conversation list.
- `POST /conversations` — create conversation.
- `GET /conversations/:id` — load conversation.
- `PATCH /conversations/:id` — update language.
- `DELETE /conversations/:id` — delete conversation.
- `POST /conversations/:id/messages` — send text message.
- `POST /conversations/:id/audio-messages` — send voice message.
- `GET /languages` — supported languages for the language selector.
- `POST /speech/synthesize` — text-to-speech for read-aloud.

## Known limitations / potential improvements

- The build produces a single large JS chunk; code-splitting by route or component could reduce initial load.
- There is no frontend test runner configured yet. Adding Vitest + React Testing Library would improve confidence in the UI.
