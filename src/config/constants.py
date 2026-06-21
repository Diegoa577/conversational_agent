from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

CHROMA_COLLECTION_NAME = "knowledge_base"

EMBEDDING_PROVIDER = "sentence-transformers"
SENTENCE_TRANSFORMER_MODEL = "paraphrase-multilingual-mpnet-base-v2"

ENABLE_RAG = True
RAG_CHUNK_SIZE = 500
RAG_CHUNK_OVERLAP = 50
RAG_SCORE_THRESHOLD = 0.6
RAG_FALLBACK_LANGUAGE = "en"
RAG_TIMEOUT_SECONDS = 10.0

ENABLE_SPEECH = True
SPEECH_TIMEOUT_SECONDS = 30.0
SPEECH_STT_PROVIDER = "whisper"
SPEECH_TTS_PROVIDER = "gtts"
WHISPER_MODEL_SIZE = "small"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"
PIPER_VOICE_EN = "en_US-lessac-medium"
PIPER_VOICE_ES = "es_ES-davefx-medium"
SPEECH_AUDIO_OUTPUT_FORMAT = "mp3"
SPEECH_MODELS_DIR = DATA_DIR / "speech_models"

LOG_FORMAT = "console"
OTEL_SERVICE_NAME = "conversational-customer-support-agent"
OTEL_TRACES_EXPORTER = "otlp"
OTEL_LOG_TO_CONSOLE = False
ENABLE_METRICS = True
METRICS_ENDPOINT = "/metrics"
READINESS_CHECK_LLM_REACHABILITY = False

KIMI_BASE_URL = "https://api.moonshot.ai/v1"

CORS_ALLOW_METHODS = ["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = ["Content-Type", "Authorization"]

ANONYMIZED_TELEMETRY = "FALSE"
