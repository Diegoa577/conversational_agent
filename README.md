# Conversational Customer Support Agent

A FastAPI-based conversational AI agent that conducts short customer support interviews, extracts structured issue data, maintains multi-turn context, persists conversations as JSON, and uses an LLM to drive the dialogue.

## Features

- **Natural multi-turn conversation** with a customer support agent persona
- **Structured data extraction**: order number, problem category, description, urgency level
- **Conversation context persistence** in JSON format
- **Automatic conversation summary** and sentiment detection
- **Frustration handling**: automatic escalation flag, empathy message, and urgency bump when the customer is frustrated
- **Multi-language support** (English, Spanish): manual `EN`/`ES` selector in the UI, with backend automatic language detection when no language is specified; translated system prompts and empathy messages
- **Voice support**: hands-free audio messages with local Whisper STT and gTTS/Piper TTS (English/Spanish)
- **RAG support** via Chroma vector database with local Hugging Face embeddings, document chunking, language filtering, similarity threshold, and parent-document metadata
- **Resilience and safety**: per-IP rate limiting, audio upload validation, optimistic locking on conversation writes, and `request_id` / trace correlation for every request
- **Clean layered architecture** inspired by Domain-Driven Design
- **Docker** support for easy local deployment

## Tech Stack

- Python 3.11
- FastAPI + Uvicorn
- Pydantic + Pydantic Settings
- Multiple LLM providers (OpenAI, Kimi, Google Gemini) selected in the UI, with a central model registry for provider-specific quirks; providers are discovered from configured API keys
- Local Hugging Face embeddings via sentence-transformers for RAG (no API key required)
- Local Whisper (faster-whisper) for STT and gTTS/Piper for TTS
- Chroma vector database
- Prometheus metrics via `prometheus-fastapi-instrumentator`
- OpenTelemetry tracing
- Structured logging with `structlog`
- pytest
- Docker & Docker Compose
- React 19 + TypeScript + Vite
- Material UI v6
- i18next (frontend UI translations)

## Project Structure

```
conversational_agent/
├── src/
│   ├── main.py                       # FastAPI entry point + global exception handlers
│   ├── api/
│   │   ├── dependencies.py           # Dependency injection
│   │   ├── exception_handlers.py     # Centralized error-to-HTTP mapping
│   │   ├── i18n_helpers.py           # Request language resolution
│   │   ├── middleware/
│   │   │   └── request_context.py    # request_id / trace_id logging context
│   │   ├── rate_limiter.py           # In-memory per-IP rate limiting
│   │   ├── upload_utils.py           # Audio upload validation
│   │   └── routes/
│   │       ├── conversation_routes.py
│   │       ├── health.py             # /health and /ready probes
│   │       ├── language_routes.py    # GET /languages
│   │       ├── llm_routes.py         # GET /providers
│   │       └── speech_routes.py      # /speech/transcribe and /speech/synthesize
│   ├── config/
│   │   ├── constants.py              # Application defaults (RAG, speech, observability)
│   │   └── settings.py               # Environment settings (Pydantic)
│   ├── database/
│   │   └── json_storage.py           # Low-level JSON persistence with locking + quarantine
│   ├── domain/
│   │   ├── entities.py               # Conversation, Message, CustomerIssue, PartialCustomerIssue, IssueSummary
│   │   ├── value_objects.py          # UrgencyLevel, ProblemCategory, Sentiment
│   │   ├── extracted_data.py         # Structured extracted issue aggregate
│   │   └── exceptions.py             # Domain errors
│   ├── infrastructure/
│   │   └── llm/
│   │       └── llm_catalog.py        # Supported LLM model registry
│   ├── models/
│   │   └── schemas.py                # Pydantic request/response schemas
│   ├── repositories/
│   │   ├── conversation_repository.py
│   │   └── extracted_data_repository.py
│   ├── services/
│   │   ├── conversation_service.py   # Application/business logic + optimistic locking
│   │   ├── llm_factory.py            # Creates the configured LLM adapter
│   │   ├── llm_service.py            # LLM port + OpenAI/Kimi/Gemini adapters
│   │   ├── rag_service.py            # Chroma-based semantic retrieval
│   │   ├── sentiment_policy.py       # Rules for handling negative/frustrated sentiment
│   │   ├── speech_to_text_service.py # STT port + Whisper adapter
│   │   ├── text_to_speech_service.py # TTS port + gTTS/Piper adapters
│   │   ├── speech_service_factory.py # Creates configured STT/TTS instances
│   │   └── voice_conversation_service.py # Audio/text orchestrator
│   └── utils/
│       ├── prompts.py                # LLM prompt templates
│       ├── chunking.py               # Sentence-aware document chunking for RAG
│       ├── embedding_factory.py      # sentence-transformers embedding builder
│       ├── i18n.py                   # Language detection and translations
│       ├── logging.py                # Structured logging (structlog)
│       ├── metrics.py                # Prometheus custom metrics + instrumentation
│       └── tracing.py                # OpenTelemetry tracer configuration
├── data/
│   ├── knowledge_base.json           # RAG knowledge base source
│   ├── conversations/                # Persisted JSON conversations
│   └── extracted/                    # Persisted extracted structured data
├── scripts/
│   ├── ingest_knowledge_base.py      # Ingests KB into Chroma
│   ├── download_speech_models.py     # Pre-downloads Whisper model for Docker
│   └── export_openapi.py             # Exports OpenAPI spec to docs/openapi.yaml
├── docs/
│   ├── MANUAL_TESTING.md             # Full assignment manual testing guide
│   └── openapi.yaml                  # Exported OpenAPI specification
├── tests/                            # pytest suite (API, service, domain, RAG, speech, observability)
├── frontend/                         # React + Material UI chat interface
│   ├── src/
│   │   ├── api/                      # Typed Axios client and shared TypeScript types
│   │   ├── components/               # ChatPage, MessageBubble, ExtractedDataPanel, ConversationList, AudioRecorder, AudioPlayer, etc.
│   │   ├── i18n/                     # UI translation resources (en/es) and i18n setup
│   │   ├── theme.ts                  # Orbio AI branded MUI theme
│   │   ├── index.css                 # Global reset, focus and reduced-motion styles
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts                # Vite config with Docker HMR plugin
│   ├── tsconfig*.json
│   ├── eslint.config.js
│   └── Dockerfile.dev                # Dev server image for docker-compose
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Setup

### 1. Clone and enter the project

```bash
cd conversational_agent
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and add the API keys for the providers you want to use. The provider and model are selected in the chat UI; only providers with a configured API key are shown.

```env
# OpenAI
OPENAI_API_KEY=sk-your-key-here
# OPENAI_BASE_URL=https://api.openai.com/v1

# Kimi (Moonshot)
KIMI_API_KEY=your-kimi-key
KIMI_BASE_URL=https://api.moonshot.ai/v1

# Google Gemini
GEMINI_API_KEY=...

# ChromaDB connection (Docker overrides these automatically).
CHROMA_HOST=localhost
CHROMA_PORT=8001

# CORS origins (adjust for production).
CORS_ALLOW_ORIGINS=http://localhost:5173,http://localhost:8000

# Optional: OpenTelemetry collector endpoint.
# OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

Supported LLM providers and models are declared in `src/infrastructure/llm/llm_catalog.py`. The frontend fetches the available options from `GET /providers`, and each message is sent with the selected `provider` and `model`. Each catalog entry can specify provider-specific generation settings (temperature, top-p, JSON mode, etc.) so provider quirks are handled transparently.

> **Note on Gemini:** The `google-generativeai` SDK stores the API key in a module-level global configuration. The adapter tracks the last configured key to avoid unnecessary reconfiguration, but it does **not** support using multiple Gemini API keys inside the same process. Creating a second instance with a different key replaces the global key and emits a warning.

Embeddings run locally via `sentence-transformers` using a Hugging Face model; no API key is required for RAG.

### 3. Run with Docker Compose (recommended)

If you already have Docker installed, this is the fastest way to run the whole stack (API + Chroma).

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000` and Chroma at `http://localhost:8001`.

> **Note on Linux/WSL hosts:** the container runs as a non-root user (UID/GID 1000 by default). If your host user has a different UID/GID, the bind mount `./data:/app/data` may be unreadable or unwritable. Build with matching IDs, for example:
>
> ```bash
> USER_ID=$(id -u) GROUP_ID=$(id -g) docker-compose up --build
> ```
>
> On Windows with Docker Desktop the default values usually work.

### 4. Ingest the knowledge base into Chroma (optional)

RAG is enabled by default. It uses local `sentence-transformers` embeddings, so no API key is required.

```bash
docker-compose up -d chroma
python scripts/ingest_knowledge_base.py
```

This embeds `data/knowledge_base.json` into Chroma for semantic retrieval. Documents are first split into overlapping chunks, and each chunk stores parent-document metadata (`document_id`, `title`, `chunk_index`, `language`) so retrieval can cite the source.

The script is **idempotent**: it stores a hash of the knowledge-base file in `data/.kb_hash` and skips ingestion when the file has not changed. Use `--force` to re-ingest anyway:

```bash
python scripts/ingest_knowledge_base.py        # ingest only if changed
python scripts/ingest_knowledge_base.py --force
```

### 4b. RAG configuration

RAG defaults (chunk sizes, score threshold, fallback language, etc.) live in `src/config/constants.py`. Change them there if you need to tune retrieval behavior for your deployment.

The `TextChunker` tries to keep sentences together; if a single sentence exceeds the default chunk size, it falls back to a character-level split.

Retrieval filters chunks by the detected (or provided) customer language and falls back to English when no relevant chunks are found in that language. Chunks with a cosine distance above the configured threshold are discarded.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/conversations` | Start a new conversation |
| GET | `/conversations` | List all conversations |
| GET | `/conversations/{id}` | Get conversation + extracted data |
| PATCH | `/conversations/{id}` | Update conversation metadata (language, completion status, flags) |
| DELETE | `/conversations/{id}` | Delete a conversation and its extracted data |
| POST | `/conversations/{id}/messages` | Send a user message |
| POST | `/conversations/{id}/audio-messages` | Send an audio message (STT + LLM + TTS) |
| POST | `/speech/transcribe` | Transcribe an audio file to text |
| POST | `/speech/synthesize` | Synthesize text to speech (MP3) |
| GET | `/health` | Liveness probe |
| GET | `/ready` | Readiness probe (data, Chroma, LLM providers) |
| GET | `/metrics` | Prometheus metrics |
| GET | `/providers` | Available LLM providers and models |
| GET | `/languages` | Supported conversation languages |
| GET | `/docs` | Swagger UI (interactive docs) |
| GET | `/openapi.json` | OpenAPI specification (JSON) |

Interactive docs are available at `http://localhost:8000/docs`.

## Example Usage

```bash
# Start a conversation
CONVERSATION_ID=$(curl -s -X POST http://localhost:8000/conversations | jq -r '.id')

# Send messages (provider and model are required; pick one available in your setup)
curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{"content": "Hi, I have a problem with order ABC12345", "provider": "openai", "model": "gpt-4o-mini"}' | jq

curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{"content": "It is a product defect: the screen arrived cracked. It is urgent.", "provider": "openai", "model": "gpt-4o-mini"}' | jq

# Retrieve conversation
curl -s "http://localhost:8000/conversations/${CONVERSATION_ID}" | jq

# Update conversation metadata (e.g., mark for escalation)
curl -s -X PATCH "http://localhost:8000/conversations/${CONVERSATION_ID}" \
  -H "Content-Type: application/json" \
  -d '{"flags": {"requires_escalation": true}}' | jq

# Delete conversation
curl -s -X DELETE "http://localhost:8000/conversations/${CONVERSATION_ID}"
```

## Web UI

A React + TypeScript + Material UI frontend is included in `frontend/`. It is styled with the Orbio AI brand palette and lets you chat with the agent while watching structured data, sentiment, and escalation status update in real time.

### Frontend stack

- **React 19** with functional components and hooks
- **TypeScript 6** with strict configuration
- **Vite 8** for fast development and production builds
- **Material UI v6** with Emotion for styled components
- **i18next** + `react-i18next` for UI translations (English and Spanish)
- **Axios** for API communication
- **ESLint 9** with `typescript-eslint`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`, and `eslint-plugin-jsx-a11y`

### Frontend structure

```
frontend/
├── src/
│   ├── api/
│   │   ├── client.ts              # Axios client and API calls
│   │   └── types.ts               # Shared TypeScript types
│   ├── components/
│   │   ├── ChatPage.tsx           # Main page: state, chat area, side panel
│   │   ├── MessageBubble.tsx      # User/assistant message rendering
│   │   ├── ExtractedDataPanel.tsx # Live ticket summary and progress
│   │   ├── ProviderModelSelector.tsx # Provider/model selector
│   │   ├── LanguageToggle.tsx     # UI language switcher
│   │   ├── ConversationList.tsx   # Sidebar conversation list
│   │   ├── AudioRecorder.tsx      # Microphone recording button
│   │   ├── AudioPlayer.tsx        # Base64 audio playback button
│   │   ├── TypingIndicator.tsx    # Animated typing dots
│   │   └── ErrorBoundary.tsx      # Global React error boundary
│   ├── i18n/
│   │   ├── index.ts               # i18n initialization
│   │   ├── en.json                # English translations
│   │   ├── es.json                # Spanish translations
│   │   └── i18next.d.ts           # TypeScript declarations
│   ├── theme.ts                   # Orbio AI MUI theme and brand colors
│   ├── index.css                  # Global reset, focus and motion preferences
│   ├── App.tsx                    # Root component
│   └── main.tsx                   # React entry point
├── index.html
├── package.json
├── package-lock.json
├── vite.config.ts                 # Vite config with Docker HMR plugin
├── tsconfig*.json
├── eslint.config.js
└── Dockerfile.dev                 # Dev server image for docker-compose
```

### Architecture and data flow

`ChatPage.tsx` is the single source of truth for the UI state. It loads the conversation list, available LLM providers, and supported languages on mount, then orchestrates every interaction:

1. **Start or select a conversation** — creates or fetches a `Conversation` from the API and activates it.
2. **Send a text message** — appends an optimistic user message, calls `POST /conversations/{id}/messages`, and merges the assistant reply plus extracted data back into the active conversation.
3. **Send a voice message** — records audio via the Web `MediaRecorder`, uploads it to `POST /conversations/{id}/audio-messages`, and replaces the optimistic placeholder with the transcribed user message and assistant reply.
4. **Switch language** — updates the UI via i18next and patches the conversation language on the backend so replies stay consistent.
5. **Read aloud** — calls `POST /speech/synthesize` to generate audio for any assistant message and plays it in the browser.

All API calls are typed against the shared types in `api/types.ts`. The Axios client uses `import.meta.env.VITE_API_URL` when set; otherwise it relies on the same origin (Vite dev proxy in development, FastAPI static serving in production).

### Components

| Component | Responsibility |
|-----------|----------------|
| `ChatPage` | Main layout, state management, API orchestration, optimistic updates |
| `ConversationList` | Sidebar with new/create, select, delete, and relative timestamps |
| `MessageBubble` | Renders user/assistant messages, empathy prefix, timestamps, and read-aloud controls |
| `ExtractedDataPanel` | Live ticket summary: extracted fields, completion progress, sentiment chip, escalation alert |
| `ProviderModelSelector` | Dropdowns for LLM provider and model fetched from `GET /providers` |
| `LanguageToggle` | Toggle button group for English/Spanish UI and conversation language |
| `AudioRecorder` | Click-to-record microphone with browser support detection and error handling |
| `AudioPlayer` | Play/stop button for base64-encoded TTS replies |
| `TypingIndicator` | Animated dots shown while waiting for the assistant |
| `ErrorBoundary` | Catches render errors and shows a reloadable error screen |

### Theme and styling

The UI uses a custom MUI theme in `src/theme.ts` built around the Orbio AI brand:

- **Lime accent:** `#97FF48`
- **Dark green:** `#20271A` (primary text and header)
- **Warm off-white:** `#F6F3EC` (page background)
- **Pale green:** `#F5FFEE` (chat header and input background)
- **Sage:** `#DAE3D3` (borders and dividers)

The theme configures rounded buttons (`borderRadius: 24`), a 44px minimum touch target for icon buttons, visible `:focus-visible` outlines, and responsive font sizes.

### Internationalization

The frontend UI is fully translated via `i18next`. Users can switch between **English** and **Spanish** using the toggle in the header. The selected language is persisted to `localStorage` and:

- Updates all UI labels, placeholders, error messages, and relative timestamps.
- Patches the active conversation language on the backend so the agent replies in the chosen language.
- Keeps internal enum values (problem category, urgency) in English for stable API parsing.

Translation files live in `src/i18n/en.json` and `src/i18n/es.json`.

### Accessibility

- Visible `:focus-visible` outlines on all interactive elements.
- `aria-label`, `aria-live`, and `role` attributes on chat messages, alerts, and controls.
- Minimum 44x44px touch targets for icon buttons.
- Reduced-motion media query disables animations for users who prefer reduced motion.
- Form inputs have associated labels.
- Color contrast meets WCAG AA for body text.

### Configuration

The frontend reads its API URL from the environment variable `VITE_API_URL`. In most cases you do not need to set it:

- **Local dev:** Vite proxies `/conversations`, `/providers`, `/languages`, `/health`, and `/speech` to `http://localhost:8000`.
- **Production:** FastAPI serves the built files from `frontend/dist/`, so API calls hit the same origin.

To point the frontend at a different backend, create `frontend/.env.local`:

```env
VITE_API_URL=http://localhost:8000
```

### Run the UI in development mode

Requires Node.js 20+ and a running API backend.

```bash
cd frontend
npm install
npm run dev
```

The dev server starts at `http://localhost:5173` and proxies API calls to `http://localhost:8000`.

### Build the UI for production

```bash
cd frontend
npm install
npm run build
```

This outputs static files to `frontend/dist`. When the FastAPI app starts, it serves those files at `/` so the entire application is available on `http://localhost:8000`.

### UI via Docker Compose

The included `Dockerfile` builds the frontend in a multi-stage image, so no local Node setup is required:

```bash
docker-compose up --build
```

Then open `http://localhost:8000`.

#### Hot reload while Docker is running

`docker-compose.yml` includes a `frontend` service that runs the Vite dev server inside Docker. When it is running, any change you save in `frontend/src` is reflected instantly in the browser **without rebuilding or restarting any container**.

```bash
docker-compose up --build
```

Then open the **dev UI** (hot reload):

```
http://localhost:5173
```

The dev server proxies API calls to the `agent` service inside the Docker network.

- **Dev UI (hot reload):** `http://localhost:5173`
- **Production build served by FastAPI:** `http://localhost:8000`

> **Important:** For development with live reload, use `http://localhost:5173`. The app on `http://localhost:8000` is the production build baked into the `agent` image; it only updates after a rebuild.

> **Tip:** If file changes are not detected on Windows, `CHOKIDAR_USEPOLLING=true` is already enabled in the `frontend` service, and Vite is configured to poll for changes automatically via a custom `docker-watch-src` plugin in `vite.config.ts`.

### Lint the frontend

```bash
cd frontend
npm run lint
```

ESLint is configured for TypeScript, React, hooks, refresh, and JSX accessibility rules.

### UI Features

- Branded chat interface using Orbio AI colors (`#97FF48` lime accent on warm off-white `#F6F3EC`)
- Conversation sidebar with create, select, delete, and relative timestamps
- Real-time extracted issue panel (order number, category, description, urgency)
- Live completion progress checklist with visual progress bar
- Sentiment indicator (neutral, positive, frustrated) and escalation alert
- Empathy message highlight when frustration is detected
- Language override (English, Spanish) with persisted preference
- Provider/model selector discovered from configured API keys
- Voice input via microphone button and voice output toggle
- Read-aloud button on every assistant message
- Responsive layout for desktop and mobile
- Optimistic UI updates and request cancellation when switching conversations

## Running Tests

Tests are designed to run inside Docker. The repository includes a dedicated `test` service (profile `test`) that ships with `pytest`, `httpx` and the rest of the dev dependencies already installed.

Run the full suite:

```bash
docker compose --profile test up --build test
```

Or, using the convenience wrapper:

```bash
# Linux / macOS / WSL
scripts/run_tests.sh

# Windows PowerShell
.\scripts\run_tests.ps1
```

Run a specific test file or pass extra pytest flags:

```bash
# Linux / macOS / WSL
scripts/run_tests.sh tests/test_rag_service.py -v

# Windows PowerShell
.\scripts\run_tests.ps1 tests/test_rag_service.py -v
```

The `test` service automatically connects to the `chroma` container, so RAG tests work without any local setup.

## Manual Testing

For a complete step-by-step guide to manually test every assignment requirement **from the web UI** — conversation flow, structured extraction, JSON persistence, multi-turn memory, sentiment/escalation, multi-language support, voice, RAG, and error handling — see [`docs/MANUAL_TESTING.md`](docs/MANUAL_TESTING.md).

The guide includes multiple UI test methods (happy path, corrections, partial extraction, sentiment, multi-language, voice, provider switching, RAG, conversation management, responsive layout, and error handling) plus a reduced `curl` appendix for direct API validation.

## Partial Extraction

The agent does not require the customer to provide all issue fields in a single message. Instead, it builds a `PartialCustomerIssue` turn by turn:

```json
{
  "extracted_issue": {
    "order_number": "ABC12345",
    "category": null,
    "description": null,
    "urgency": null
  },
  "missing_fields": ["category", "description", "urgency"],
  "is_complete": false
}
```

Only when the LLM has collected and validated all four fields (`order_number`, `category`, `description`, `urgency`) is the issue promoted to a complete `CustomerIssue` and the conversation can be marked complete. Invalid or incomplete values are kept as `null` and reported back in `missing_fields`, so the assistant can ask for them explicitly.

## System Architecture Overview

The project uses a layered architecture with clear separation of concerns:

1. **Domain** (`src/domain/`): Pure business entities, value objects, extracted data, and domain exceptions. No external dependencies.
2. **Infrastructure** (`src/infrastructure/`): External adapters and provider catalogs, such as the LLM model catalog.
3. **Models** (`src/models/`): Pydantic schemas for API request/response validation.
4. **Repositories** (`src/repositories/`): Persistence abstraction and JSON implementation for conversations and extracted data.
5. **Database** (`src/database/`): Low-level JSON file storage primitives.
6. **Services** (`src/services/`): Application logic (`ConversationService`), LLM port/adapters (`LLMService`, `OpenAILLMService`, `KimiLLMService`, `GeminiLLMService`), factory (`LLMFactory`), Chroma-based RAG retrieval (`RagService`), and sentiment policy (`SentimentPolicy`).
7. **API** (`src/api/`): FastAPI routers and dependency injection.
8. **Config** (`src/config/`): Centralized environment configuration.
9. **Utils** (`src/utils/`): Shared helpers including prompt templates, language detection/translations (`i18n`), and `TextChunker` for RAG ingestion.
10. **Scripts** (`scripts/`): One-off utilities like the knowledge base ingestion script.

## Key Design Decisions

- **Flat, feature-oriented folders**: `domain`, `repositories`, `services`, `api`, etc. are top-level under `src/`, making the project easy to navigate.
- **Repository pattern**: Business logic is decoupled from JSON persistence via `ConversationRepository`.
- **LLM as a service port**: `LLMService` abstraction and `LLMFactory` allow swapping between OpenAI, Kimi, and Gemini per message without touching core logic. The UI discovers available providers via `GET /providers`, and each message carries the selected `provider` and `model`. A central model registry (`src/infrastructure/llm/llm_catalog.py`) keeps provider-specific quirks isolated from the adapters.
- **Single structured LLM call per turn**: The model returns both the natural reply and structured extracted data in one JSON response.
- **RAG via Chroma with chunking and language filtering**: Knowledge base documents are split into overlapping chunks before ingestion. Each chunk keeps metadata (`document_id`, `title`, `chunk_index`, `language`) so retrieved context can cite its source and be filtered by customer language. A cosine-distance threshold filters low-relevance chunks, with automatic fallback to the configured default language.
- **Deterministic sentiment policy**: The LLM detects sentiment, but a separate `SentimentPolicy` decides when to escalate, inject empathy, or raise urgency. This keeps business rules explicit, testable, and independent of the LLM provider.
- **Language-aware prompts**: The system prompt is localized based on the detected (or user-provided) language, while the JSON response schema stays in English internally for stability.

## Sentiment & Escalation

When the LLM reports a `frustrated` (or `angry`) sentiment, `SentimentPolicy` automatically:

- Prepends an empathy message to the assistant reply.
- Sets `conversation.flags.requires_escalation = true` so a human operator can review the case.
- Raises the issue urgency to `high` (or keeps it at `high`) when the conversation is completed.

These fields are returned in the `SendMessageResponse`:

```json
{
  "reply": "I understand this is frustrating, and I'm here to help. I will check your order now.",
  "sentiment": "frustrated",
  "requires_escalation": true,
  "empathy_message": "I understand this is frustrating, and I'm here to help."
}
```

## Multi-language Support

The backend auto-detects the customer's language on every turn using `langdetect` when the request does not include an explicit `language`. Supported languages: **English (`en`)** and **Spanish (`es`)**. The web UI uses a manual `EN`/`ES` toggle, and you can also override detection by sending an explicit `language` field via the API:

```bash
curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{"content": "Hola, quiero un reembolso", "language": "es", "provider": "openai", "model": "gpt-4o-mini"}' | jq
```

The system prompt is translated so the model replies in the detected language, while the internal JSON schema and enum values (category, urgency) remain in English for stable parsing.

## Voice Support

The agent supports voice input and output for a fully hands-free experience:

- **Speech-to-Text (STT):** local [Whisper](https://github.com/openai/whisper) via `faster-whisper`.
- **Text-to-Speech (TTS):** [gTTS](https://github.com/pndurette/gTTS) by default (free, Google Translate voices) with Spanish and English support.
- **Alternative TTS provider:** [Piper](https://github.com/rhasspy/piper) can be configured.

Voice is available in the web UI via the microphone button next to the message input. Hold to record, release to send, and use the speaker icon on assistant replies to hear the response.

### Configuration

Voice features are enabled by default. Provider, model size, voices and output format are configured in `src/config/constants.py`. Edit that file if you want to switch TTS provider, use a different Whisper model, etc.

To disable voice endpoints, set `ENABLE_SPEECH = False` in `src/config/constants.py`. The microphone button remains visible in the UI, but the backend will return HTTP 503 for speech requests.

### API examples

Send an audio message:

```bash
curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/audio-messages" \
  -F "audio=@recording.webm" \
  -F "provider=openai" \
  -F "model=gpt-4o-mini" \
  -F "synthesize_reply=true" | jq
```

Standalone TTS:

```bash
curl -s -X POST "http://localhost:8000/speech/synthesize" \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello, how can I help you?", "language": "en"}' \
  --output speech.mp3
```

Standalone STT:

```bash
curl -s -X POST "http://localhost:8000/speech/transcribe" \
  -F "audio=@recording.webm" | jq
```

## Observability

The backend exposes production-ready observability endpoints and structured instrumentation:

- **Prometheus metrics** at `GET /metrics`: RED metrics per HTTP route plus domain metrics for LLM calls (`llm_request_duration_seconds`, `llm_request_total`), RAG retrieval (`rag_retrieval_total`), escalations (`escalation_attempts_total`) and speech processing.
- **OpenTelemetry tracing** auto-instruments FastAPI and creates manual spans for LLM, RAG, conversation and speech operations. Set `OTEL_EXPORTER_OTLP_ENDPOINT` to send traces to a collector.
- **Structured logging** via `structlog`. Logs default to console format; edit `LOG_FORMAT` in `src/config/constants.py` to emit JSON. Every request gets a `request_id` (also returned in the `X-Request-ID` header) and the current `trace_id` is included when tracing is enabled.
- **Health probes**: `GET /health` (liveness) and `GET /ready` (readiness, checks data directory writability, Chroma when RAG is enabled, and configured LLM providers).
- **Swagger / OpenAPI**: interactive docs at `/docs`, raw spec at `/openapi.json`, and a committed `docs/openapi.yaml` exported via `scripts/export_openapi.py`.

## Potential Improvements

- Replace JSON files with PostgreSQL or MongoDB for production scale.
- Add authentication, authorization, and per-user rate limiting backed by Redis.
- Evaluate alternative vector databases (e.g., Qdrant, Pinecone) for larger-scale RAG.
- Support streaming responses via WebSocket or Server-Sent Events.
- Add more supported languages by extending `src/utils/i18n.py`.
- Add a circuit breaker for LLM providers.
- Extend the web UI with dark mode and RAG source citations (a conversation history sidebar is already available).
