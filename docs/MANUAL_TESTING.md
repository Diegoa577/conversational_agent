# Manual Testing Guide from the Web UI — Conversational Customer Support Agent

This document describes how to manually test **the entire assignment and implemented features from the React web interface**, without relying on `curl` or the console. It also includes an appendix with API commands for those who want to verify endpoints directly.

## Table of contents

1. [Environment setup](#1-environment-setup)
2. [General UI navigation](#2-general-ui-navigation)
3. [Test methods from the UI](#3-test-methods-from-the-ui)
   - [A. Complete conversational flow](#a-complete-conversational-flow-happy-path)
   - [B. Correction and multi-turn memory](#b-correction-and-multi-turn-memory)
   - [C. Partial extraction and validation](#c-partial-extraction-and-validation)
   - [D. Sentiment and escalation](#d-sentiment-and-escalation)
   - [E. Multi-language](#e-multi-language)
   - [F. Voice (STT/TTS)](#f-voice-stttts)
   - [G. Provider and model switching](#g-provider-and-model-switching)
   - [H. RAG from the UI](#h-rag-from-the-ui)
   - [I. Conversation management](#i-conversation-management)
   - [J. Responsive and mobile design](#j-responsive-and-mobile-design)
   - [K. Error handling](#k-error-handling)
4. [Final checklist](#4-final-checklist)
5. [Appendix: API tests with curl](#5-appendix-api-tests-with-curl)

---

## 1. Environment setup

### 1.1 Prerequisites

- Docker and Docker Compose installed.
- At least one LLM API key configured: OpenAI, Kimi (Moonshot), or Google Gemini.
- (Optional) Node.js 20+ if you prefer to run the frontend outside Docker.
- (Optional) Microphone and speakers to test voice.

### 1.2 Configuration

```bash
cd conversational_agent
cp .env.example .env
```

Edit `.env` and add the keys for the providers you will use:

```env
OPENAI_API_KEY=sk-your-openai-key-here
KIMI_API_KEY=your-kimi-key
GEMINI_API_KEY=your-gemini-key
```

Required environment variables (the rest live in `src/config/constants.py`):

```env
CHROMA_HOST=localhost
CHROMA_PORT=8001
```

> **Note:** `.env` is in `.gitignore`. Never commit it to the repository.

### 1.3 Start with Docker Compose

```bash
cd conversational_agent
docker-compose up --build
```

Available services:

| Service | URL | Description |
|---------|-----|-------------|
| UI dev (hot reload) | http://localhost:5173 | Vite dev server with HMR and proxy to backend |
| API + production UI | http://localhost:8000 | FastAPI serves the built frontend |
| ChromaDB | http://localhost:8001 | Vector database for RAG |

For manual testing **use http://localhost:5173**, since it reflects changes without rebuilding.

### 1.4 Knowledge base ingestion for RAG

With Chroma running:

```bash
python scripts/ingest_knowledge_base.py
```

You should see something like:

```text
Ingested 6 entries into 12 chunks.
Languages: {'en': 6, 'es': 6}
```

The script is idempotent. To force re-ingestion:

```bash
python scripts/ingest_knowledge_base.py --force
```

---

## 2. General UI navigation

Before testing, identify these areas:

### Top bar
- **Agent icon + title**: "Support Agent" / "Orbio AI Support".
- **Language selector**: `EN`, `ES`.
- **Settings button** (gear): opens the provider/model and voice options drawer.

### Left panel (desktop) / Left drawer (mobile)
- **"Conversations" title**.
- **"New" button**: creates a new conversation.
- **Conversation list**: sorted by date, shows category and preview.
- **Trash icon**: deletes conversation with confirmation.

### Central chat area
- **Chat header**: shows "Support Chat" and the provider/model selector (desktop).
- **Message area**: user bubbles (dark background) and assistant bubbles (white background).
- **Typing indicator**: animated dots while waiting for a response.
- **Text input**: multiline field + microphone button + send button.

### Right panel — Extracted data
- **Red alert**: appears if `requires_escalation = true`.
- **Sentiment chip**: neutral, frustrated, positive, etc.
- **Empathy alert**: appears when an empathy message is injected.
- **Summary**: key points detected by the LLM.
- **Extracted data**: order number, category, description, urgency.
- **Progress bar** and **checklist** for completeness.
- **Green alert**: "Ticket is complete and saved." when `is_complete = true`.

### Settings drawer (right)
- **Provider** and **model** selector.
- **Language** selector.
- **"Synthesize voice replies" switch**: enables/disables TTS on voice messages.

---

## 3. Test methods from the UI

Each method includes: exact steps, suggested phrases, what to observe in each screen area, and how to know it worked.

---

### A. Complete conversational flow (happy path)

**Objective:** verify that the agent collects order number, category, description, and urgency progressively, marks the ticket as complete, and persists the data.

| Step | UI action | Message to send | What to verify in the right panel |
|------|-----------|-----------------|-----------------------------------|
| 1 | Click **"Start new conversation"** or **"New"**. | — | Conversation is created; input is enabled. |
| 2 | Type the message and press Enter or the send button. | `Hi, I have an issue with order ORD123456` | **Order number**: ORD123456. Checklist: ✅ Order number. 3 fields remaining. |
| 3 | Answer the assistant's question. | `It's a delivery problem` | **Category**: Delivery. Description and urgency remaining. |
| 4 | Describe the problem. | `The package never arrived and the tracking hasn't updated in a week` | **Description**: captured text. Urgency remaining. |
| 5 | Indicate urgency. | `It's urgent, I need it before Friday` | **Urgency**: high (red chip). Progress bar at 100%. |
| 6 | Observe the final response. | — | Green alert appears: **"Ticket is complete and saved."** `is_complete: true`. |
| 7 | Reload the page (`F5`). | — | The conversation remains in the list; selecting it restores history and extracted data. |

**Additional verification:**
- Check that `data/conversations/<uuid>.json` and `data/extracted/<uuid>.json` exist.
- The `extracted` file should contain all 4 validated fields.

---

### B. Correction and multi-turn memory

**Objective:** verify that the agent updates already extracted data and remembers context across messages.

| Step | Message to send | Expected behavior |
|------|-----------------|-------------------|
| 1 | `I need a refund for order RFD001` | Order number and refund category are extracted. |
| 2 | `Actually the order number is RFD999` | Right panel updates **Order number** to RFD999. |
| 3 | `The item is still unused and in the original box` | Description is added; the assistant remembers it is a refund without repeating it. |
| 4 | `It's not urgent anymore` | Urgency changes to **low** or **medium** (green/yellow chip). |
| 5 | Follow-up question: `What happens next?` | Response references the current refund and order number. |

**Verification:** the conversation does not lose context when switching tabs or reloading.

---

### C. Partial extraction and validation

**Objective:** verify that invalid or incomplete fields are not marked as completed.

| Step | Message to send | What to verify |
|------|-----------------|---------------|
| 1 | `My order number is 12` | **Order number** remains empty or missing; the assistant asks for a valid number (minimum 4 alphanumeric characters). |
| 2 | `OK it's ORD12` | **Order number: ORD12** now appears. |
| 3 | `Desc: broken` | **Description** is not completed (minimum 10 characters). |
| 4 | `The screen arrived completely cracked and unusable` | **Description** is marked as completed. |

**Verification:** progress only advances when the value passes backend validation.

---

### D. Sentiment and escalation

**Objective:** verify detection of all supported sentiments and the policy rules that trigger empathy, escalation, and urgency bump.

Supported sentiment values: `positive`, `neutral`, `negative`, `frustrated`, `angry`.

The policy only injects empathy, escalates, and bumps urgency for `frustrated` and `angry`. Other sentiments are tracked but do not trigger escalation.

#### D.1 Positive

| Step | Message to send | What to verify in the UI |
|------|-----------------|--------------------------|
| 1 | `Thank you so much, my order arrived early and everything looks great. Order HAPPY123.` | Sentiment chip shows **positive** (green icon). |
| 2 | Observe the assistant's response. | No empathy prefix, no escalation alert. |
| 3 | Complete the conversation. | `requires_escalation` remains `false`. |

#### D.2 Neutral

| Step | Message to send | What to verify in the UI |
|------|-----------------|--------------------------|
| 1 | `I would like to check the status of my order NEUTRAL123.` | Sentiment chip shows **neutral** (gray/blue icon). |
| 2 | Observe the assistant's response. | Standard reply, no empathy prefix, no escalation alert. |
| 3 | Complete the conversation. | `requires_escalation` remains `false`. |

#### D.3 Negative

| Step | Message to send | What to verify in the UI |
|------|-----------------|--------------------------|
| 1 | `I am not happy with the delay on order SAD123.` | Sentiment chip shows **negative** (orange/yellow icon). |
| 2 | Observe the assistant's response. | Standard reply, no empathy prefix, no escalation alert. |
| 3 | Complete the conversation. | `requires_escalation` remains `false`. |

> **Note:** `negative` is detected but does **not** trigger empathy or escalation. Only `frustrated` and `angry` do.

#### D.4 Frustrated

| Step | Message to send | What to verify in the UI |
|------|-----------------|--------------------------|
| 1 | `This is really frustrating. My order is late and nobody updated me. Order FRUST123.` | Sentiment chip changes to **frustrated** (red icon). |
| 2 | Observe the assistant's response. | The message begins with an empathy prefix highlighted in green (e.g. "I understand this is frustrating..."). |
| 3 | Check the right panel. | Red alert: **"This conversation requires human escalation."** Urgency is bumped to **high**. |
| 4 | Complete the conversation. | The ticket is marked complete with `requires_escalation = true`. |

#### D.5 Angry

| Step | Message to send | What to verify in the UI |
|------|-----------------|--------------------------|
| 1 | `I am furious. This is completely unacceptable. I ordered two weeks ago and still nothing. Order FURIOUS123.` | Sentiment chip changes to **angry** (red icon). |
| 2 | Observe the assistant's response. | The message begins with an empathy prefix highlighted in green. |
| 3 | Check the right panel. | Red alert: **"This conversation requires human escalation."** Urgency: **high**. |
| 4 | Complete the conversation. | The ticket is marked complete with `requires_escalation = true`. |

> **Tip:** avoid borderline phrases like "This is ridiculous!" for testing `angry`; the model tends to classify them as `frustrated`. Use explicit anger words such as "furious", "outraged", or "completely unacceptable" to reliably trigger `angry`.

#### D.6 Multi-language empathy

**Spanish variant:** try `Estoy furioso. Esto es inaceptable. Mi pedido nunca llegó. Pedido ENOJADO99.` The empathy and response should be in Spanish, and the sentiment should be detected as `angry`.

---

### E. Multi-language

**Objective:** verify language handling via the UI (forced EN/ES) and API auto-detection.

#### E.1 Automatic detection (API only)

| Message | Expected language | Expected response |
|---------|-------------------|-------------------|
| `Hola, necesito ayuda con el pedido ES12345` | `es` | Assistant responds in Spanish. |
| `Hello, my order EN12345 is missing` | `en` | Assistant responds in English. |

**Verification:** the right panel shows `language: es` or `language: en` (you can inspect the network response or rely on the response language).

> **Note:** the web UI language selector only offers `EN` and `ES`, so every message sent from the UI carries an explicit language. To test true backend auto-detection, omit the `language` field using the `curl` example in the root `README.md`.

#### E.2 Forced language

1. Select **ES** in the top bar language selector.
2. Type a message in English: `Hello, I need help with my order`.
3. **Expected result:** even though the message is in English, the assistant responds in Spanish because the language was forced.

#### E.3 Empathy in Spanish

1. With language `ES` selected in the UI (or API auto-detection in Spanish).
2. Send: `Estoy furioso, mi pedido nunca llegó. Pedido FURIA77.`
3. **Expected result:** the empathy message and response are in Spanish.

---

### F. Voice (STT/TTS)

**Objective:** verify recording, transcription, response, and audio playback.

> Requires `ENABLE_SPEECH = True` in `src/config/constants.py` (default value).

#### F.1 Full voice message

1. Create or open a conversation.
2. Click the **microphone button** next to the input.
3. Say clearly: `I have a problem with order VOICE123`.
4. Click the microphone again to stop recording.
5. **Verifications:**
   - A placeholder message appears while transcribing.
   - Your transcribed message then appears as a user message.
   - The assistant responds in text.
   - A **speaker icon** and audio player appear in the assistant bubble.
   - Press the speaker icon to listen to the response.

#### F.2 Read a text response aloud

1. Send a normal text message.
2. In the assistant bubble, press the **speaker icon** (`VolumeUp`).
3. **Verification:** audio plays. The icon changes to **Stop** while playing.

#### F.3 Disable voice synthesis

1. Open the settings drawer (top right gear).
2. Turn off the **"Synthesize voice replies"** switch.
3. Send a voice message.
4. **Verification:** it is transcribed and answered, but the response does not include audio; text only.

---

### G. Provider and model switching

**Objective:** verify that the provider/model selector actually affects responses.

1. Configure at least two providers in `.env` (e.g. OpenAI and Kimi).
2. In the chat header (desktop) or settings drawer (mobile), open the **Service** selector.
3. Switch to another provider and select another model.
4. Send a message.
5. **Verification:**
   - No authentication error.
   - The response arrives with the new provider/model.
   - You can confirm by inspecting the network response (`provider`, `model`) or simply observing that the selector remains on the chosen option.

**Negative case:** select a provider whose API key you did not configure (if you have more than one in the catalog). The UI will show an error message and restore the text to retry.

---

### H. RAG from the UI

**Objective:** verify that the assistant uses the knowledge base to answer policy questions.

> Make sure you have run `python scripts/ingest_knowledge_base.py`.

| English question | Expected response (based on `data/knowledge_base.json`) |
|------------------|----------------------------------------------------------|
| `How long do I have to return a defective item?` | Should mention **30 days**, photos of the defect, replacement or refund. |
| `How long does standard delivery take?` | Should mention **3-5 business days**. |
| `What is the return policy?` | Should mention **30 days**, original packaging, refund in 5-10 business days. |

| Spanish question | Expected response |
|------------------|-------------------|
| `¿Cuánto tarda la entrega estándar?` | Should mention **3-5 días hábiles**. |
| `¿Cómo puedo rastrear mi pedido?` | Should mention the Order History page and statuses. |
| `¿Cuál es la política de reembolsos?` | Should mention **30 días**, original packaging, refund in 5-10 días hábiles. |

**Verification:** the response does not seem like a generic LLM answer; it includes specific company figures and processes.

**Negative case (outside the KB):**
- Question: `What is the weather today?`
- **Expected result:** the assistant politely indicates it can only help with customer support topics.

---

### I. Conversation management

**Objective:** verify creation, listing, selection, ordering, and deletion.

1. Create **three conversations** by sending a message in each (e.g. with different order numbers).
2. Observe the left panel:
   - Conversations are sorted by **updated date**, most recent on top.
   - Each item shows the extracted category or "New issue" if no category yet.
   - Below appears a preview of the last user message (truncated to ~60 characters).
3. Click on an old conversation.
   - **Verification:** its history and extracted data load.
4. Click the **trash icon** on a conversation.
   - Confirm in the dialog.
   - **Verification:** it disappears from the list; if it was active, the chat returns to empty state.
5. Reload the page.
   - **Verification:** the deleted conversation does not reappear.

---

### J. Responsive and mobile design

**Objective:** verify that the UI is usable on small screens.

1. Open `http://localhost:5173` in the browser.
2. Open **developer tools** (`F12`) and the device emulator, or simply resize the window to less than **900 px** wide.
3. **Verifications:**
   - The **hamburger menu icon** appears in the top bar.
   - The conversations panel is no longer visible; it opens from the hamburger menu as a left drawer.
   - The provider/model selector disappears from the chat header and is only in the settings drawer.
   - When selecting a conversation on mobile, the left drawer closes automatically.
   - The right extracted data panel is shown **below the chat** instead of beside it.
   - The microphone and send buttons are tappable without overlapping.

---

### K. Error handling

**Objective:** verify that the UI does not crash on errors and allows retrying.

| Scenario | Steps | Expected behavior |
|----------|-------|-------------------|
| **Empty input** | Press Enter without typing anything. | Send button is disabled; nothing is sent. |
| **No active conversation** | Initial state without creating a conversation. | Input field shows disabled placeholder. |
| **Provider without API key** | If you only have one provider configured, restart without a valid `.env`. | Red error message appears on load: "No LLM providers are available...". |
| **Network error / LLM down** | Send a message while the backend is not responding. | Error message appears; the text you typed is **restored in the input** to retry. |
| **Audio too short** | Press the microphone and stop immediately. | Tooltip/error appears indicating the recording is too short. |
| **Microphone permission denied** | Block the browser permission. | Error appears indicating the microphone could not be accessed. |

---

## 4. Final checklist

Use this checklist to confirm you have tested everything from the UI:

### Conversational flow and extraction
- [ ] Create a new conversation from the "New" button.
- [ ] Send messages progressively and verify the right panel updates the 4 fields.
- [ ] Verify progress bar and completeness checklist.
- [ ] Verify green alert "Ticket is complete and saved." when complete.
- [ ] Reload page and confirm persistence of history and data.
- [ ] Correct order number and urgency; verify the panel updates.
- [ ] Test validation with too short order number or description.

### Sentiment and escalation
- [ ] Send a **positive** message and see the positive sentiment chip (no escalation).
- [ ] Send a **neutral** message and see the neutral sentiment chip (no escalation).
- [ ] Send a **negative** message and see the negative sentiment chip (no escalation).
- [ ] Send a **frustrated** message and see red sentiment chip + empathy prefix.
- [ ] Send an **angry** message and see red sentiment chip + empathy prefix.
- [ ] See red escalation alert in the right panel for frustrated/angry messages.
- [ ] Confirm high urgency when the ticket is complete for frustrated/angry messages.

### Multi-language
- [ ] Spanish message with `ES` selected → response in Spanish.
- [ ] English message → response in English.
- [ ] Force ES language over English message → response in Spanish.
- [ ] Spanish empathy works correctly.

### Voice
- [ ] Record a voice message and see transcription.
- [ ] Listen to the assistant's response via the speaker icon.
- [ ] Use "Read aloud" on a text response.
- [ ] Disable voice synthesis and confirm only text arrives.

### Provider/model
- [ ] Switch provider/model and send a message without error.
- [ ] Verify the UI does not allow sending without a configured provider.

### RAG
- [ ] Ask about refund policy and see a response with KB data.
- [ ] Ask about shipping in English and Spanish.
- [ ] Ask something outside the KB and see a deflection response without hallucination.

### Conversation management
- [ ] Create multiple conversations.
- [ ] See descending order by date in the list.
- [ ] See category and preview in each item.
- [ ] Switch between conversations.
- [ ] Delete a conversation with confirmation.

### Responsive
- [ ] Test at width < 900 px.
- [ ] See hamburger menu and drawers.
- [ ] See right panel below the chat.

### Errors
- [ ] Empty input is not sent.
- [ ] Backend error shows message and restores input.
- [ ] Denied microphone permission shows error.

---

## 5. Appendix: API tests with curl

If you prefer to validate endpoints directly, here are the most useful commands. All assume the API is at `http://localhost:8000`.

### Health check

```bash
curl -s http://localhost:8000/health | jq
```

**Expected result:** `{"status": "ok"}`

### Create and complete a conversation

```bash
CONVERSATION_ID=$(curl -s -X POST http://localhost:8000/conversations | jq -r '.id')
echo "Conversation ID: $CONVERSATION_ID"

curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Hi, I have a problem with order ABC12345",
    "provider": "openai",
    "model": "gpt-4o-mini"
  }' | jq

curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "It is a product defect: the screen arrived cracked. It is urgent.",
    "provider": "openai",
    "model": "gpt-4o-mini"
  }' | jq
```

**Expected result from the last message:** `is_complete: true`, 4 extracted fields, `category: "product_defect"`, `urgency: "high"`.

### Delete a conversation

```bash
curl -s -X DELETE "http://localhost:8000/conversations/${CONVERSATION_ID}"
```

**Expected result:** HTTP 204. The files `data/conversations/<uuid>.json` and `data/extracted/<uuid>.json` disappear.

### RAG question

```bash
CONVERSATION_ID=$(curl -s -X POST http://localhost:8000/conversations | jq -r '.id')

curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/messages" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "How long do I have to return a defective item?",
    "provider": "openai",
    "model": "gpt-4o-mini"
  }' | jq '.reply'
```

**Expected result:** response that mentions **30 days**.

### Audio message

```bash
curl -s -X POST "http://localhost:8000/conversations/${CONVERSATION_ID}/audio-messages" \
  -F "audio=@recording.webm" \
  -F "provider=openai" \
  -F "model=gpt-4o-mini" \
  -F "synthesize_reply=true" | jq
```

**Expected result:** `transcription`, `reply`, `reply_audio` in base64.

---

## References

- [`README.md`](../README.md)
- [`assigment.txt`](../../assigment.txt)
