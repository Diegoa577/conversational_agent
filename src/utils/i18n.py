from typing import Any, cast

from langdetect import detect
from langdetect.lang_detect_exception import LangDetectException

from src.domain.value_objects import ProblemCategory, UrgencyLevel

SUPPORTED_LANGUAGES = {"en", "es"}
FALLBACK_LANGUAGE = "en"


def detect_language(text: str) -> str:
    """
    Detect the ISO 639-1 language code of the given text.

    Falls back to English when detection fails or the detected language is
    not supported by the agent.
    """
    if not text or not text.strip():
        return FALLBACK_LANGUAGE

    try:
        detected = cast(str, detect(text))
    except LangDetectException:
        return FALLBACK_LANGUAGE

    if detected in SUPPORTED_LANGUAGES:
        return detected
    return FALLBACK_LANGUAGE


_SYSTEM_PROMPT_TRANSLATIONS: dict[str, str] = {
    "en": "You are a helpful customer support agent for an e-commerce company.",
    "es": "Eres un agente de atención al cliente servicial de una tienda en línea.",
}

_LANGUAGE_INSTRUCTIONS: dict[str, str] = {
    "en": "Respond to the customer in English.",
    "es": "Responde al cliente en español.",
}

_EMPATHY_MESSAGES: dict[str, str] = {
    "en": "I understand this is frustrating, and I'm here to help.",
    "es": "Entiendo que esto es frustrante, y estoy aquí para ayudarte.",
}

_SUMMARY_KEY_POINTS: dict[str, str] = {
    "en": "Customer reported an issue with order {order_number}.",
    "es": "El cliente reportó un problema con el pedido {order_number}.",
}

_CATEGORIES: dict[str, dict[ProblemCategory, str]] = {
    "en": {
        ProblemCategory.ORDER_STATUS: "order status",
        ProblemCategory.REFUND: "refund",
        ProblemCategory.PRODUCT_DEFECT: "product defect",
        ProblemCategory.DELIVERY: "delivery",
        ProblemCategory.ACCOUNT: "account",
        ProblemCategory.OTHER: "other",
    },
    "es": {
        ProblemCategory.ORDER_STATUS: "estado del pedido",
        ProblemCategory.REFUND: "reembolso",
        ProblemCategory.PRODUCT_DEFECT: "defecto del producto",
        ProblemCategory.DELIVERY: "envío",
        ProblemCategory.ACCOUNT: "cuenta",
        ProblemCategory.OTHER: "otro",
    },
}

_URGENCIES: dict[str, dict[UrgencyLevel, str]] = {
    "en": {
        UrgencyLevel.LOW: "low",
        UrgencyLevel.MEDIUM: "medium",
        UrgencyLevel.HIGH: "high",
    },
    "es": {
        UrgencyLevel.LOW: "baja",
        UrgencyLevel.MEDIUM: "media",
        UrgencyLevel.HIGH: "alta",
    },
}

_FALLBACK_REPLIES: dict[str, str] = {
    "en": "I'm sorry, I didn't catch that. Could you rephrase?",
    "es": "Lo siento, no entendí bien. ¿Podrías reformularlo?",
}

_LLM_CONNECTION_ERRORS: dict[str, str] = {
    "en": (
        "I'm having trouble connecting to the language model right now. "
        "Please try again in a moment."
    ),
    "es": (
        "Estoy teniendo problemas para conectar con el modelo de lenguaje en este momento. "
        "Por favor, inténtalo de nuevo en un momento."
    ),
}

_SUMMARY_LABELS: dict[str, dict[str, str]] = {
    "en": {"category": "Category", "issue": "Issue", "default": "Customer support request"},
    "es": {
        "category": "Categoría",
        "issue": "Problema",
        "default": "Solicitud de atención al cliente",
    },
}

_SPEECH_DECODE_ERRORS: dict[str, str] = {
    "en": (
        "Could not decode the uploaded audio file. "
        "Make sure the recording is not empty and try again."
    ),
    "es": (
        "No se pudo decodificar el archivo de audio subido. "
        "Asegúrate de que la grabación no esté vacía e inténtalo de nuevo."
    ),
}

_SPEECH_EMPTY_AUDIO: dict[str, str] = {
    "en": "Audio is empty.",
    "es": "El audio está vacío.",
}

_SPEECH_TRANSCRIPTION_FAILED: dict[str, str] = {
    "en": "Could not transcribe audio. Please try again.",
    "es": "No se pudo transcribir el audio. Por favor, inténtalo de nuevo.",
}

_SPEECH_NOT_AVAILABLE: dict[str, str] = {
    "en": (
        "Speech-to-text is not available. "
        "Ensure speech is enabled in src/config/constants.py and models are downloaded."
    ),
    "es": (
        "La conversión de voz a texto no está disponible. "
        "Asegúrate de que el soporte de voz esté habilitado en src/config/constants.py "
        "y de que los modelos estén descargados."
    ),
}

_TTS_NOT_AVAILABLE: dict[str, str] = {
    "en": (
        "Text-to-speech is not available. "
        "Ensure speech is enabled in src/config/constants.py and models are downloaded."
    ),
    "es": (
        "La conversión de texto a voz no está disponible. "
        "Asegúrate de que el soporte de voz esté habilitado en src/config/constants.py "
        "y de que los modelos estén descargados."
    ),
}

_EMPTY_SYNTHESIS_TEXT: dict[str, str] = {
    "en": "Text to synthesize cannot be empty.",
    "es": "El texto a sintetizar no puede estar vacío.",
}

_EMPTY_TRANSCRIPTION: dict[str, str] = {
    "en": "Could not transcribe audio; please try again.",
    "es": "No se pudo transcribir el audio; por favor, inténtalo de nuevo.",
}

_RATE_LIMIT_EXCEEDED: dict[str, str] = {
    "en": "Rate limit exceeded. Please slow down.",
    "es": "Se ha excedido el límite de peticiones. Por favor, reduce la velocidad.",
}

_FRONTEND_BUILD_NOT_FOUND: dict[str, str] = {
    "en": "Frontend build not found. Run 'cd frontend && npm run build' first.",
    "es": "No se encontró la compilación del frontend. Ejecuta 'cd frontend && npm run build' primero.",
}

_AUDIO_UPLOAD_ERRORS: dict[str, dict[str, str]] = {
    "en": {
        "missing_content_type": "Audio content type is missing.",
        "unsupported_content_type": (
            "Unsupported audio content type: {content_type}. "
            "Allowed types: {allowed_types}."
        ),
        "missing_filename": "Audio filename is missing.",
        "unsupported_extension": (
            "Unsupported audio file extension '{extension}'. "
            "Allowed extensions: {allowed_extensions}."
        ),
        "file_too_large": "Audio file exceeds maximum size of {max_size_mb} MB.",
        "empty_file": "Audio file is empty.",
    },
    "es": {
        "missing_content_type": "Falta el tipo de contenido del audio.",
        "unsupported_content_type": (
            "Tipo de contenido de audio no soportado: {content_type}. "
            "Tipos permitidos: {allowed_types}."
        ),
        "missing_filename": "Falta el nombre del archivo de audio.",
        "unsupported_extension": (
            "Extensión de archivo de audio no soportada '{extension}'. "
            "Extensiones permitidas: {allowed_extensions}."
        ),
        "file_too_large": "El archivo de audio excede el tamaño máximo de {max_size_mb} MB.",
        "empty_file": "El archivo de audio está vacío.",
    },
}

_VALIDATION_ERRORS: dict[str, dict[str, str]] = {
    "en": {
        "order_number_alphanumeric": "Order number must be alphanumeric.",
        "order_number_min_length": "Order number must be at least 4 alphanumeric characters.",
        "order_number_empty": "Order number cannot be empty.",
        "description_min_length": "Description must be at least 10 characters.",
        "summary_min_key_points": "Summary must have at least one key point.",
        "message_empty": "Message content cannot be empty.",
        "invalid_role": "Invalid message role: {role}.",
        "language_empty": "Language cannot be empty.",
        "unsupported_language": "Unsupported language code '{value}'. Supported: {supported}.",
        "conversation_already_complete": "Conversation {conversation_id} is already complete; no more messages can be sent.",
        "conversation_not_found": "Conversation {conversation_id} not found.",
        "complete_requires_issue": "Cannot complete a conversation without a complete extracted issue.",
        "complete_requires_summary": "Cannot complete a conversation without a summary with key points.",
        "missing_credential": "{provider} provider requires an API key. Set {env_var} or pass api_key explicitly.",
        "unknown_provider": "Unsupported LLM provider '{provider}'.",
        "speech_processing_failed": "Speech processing failed: {message}",
        "audio_processing_failed": "Could not process audio: {message}",
        "partial_issue_conversion": "Cannot convert partial issue; missing fields: {missing_fields}.",
    },
    "es": {
        "order_number_alphanumeric": "El número de pedido debe ser alfanumérico.",
        "order_number_min_length": "El número de pedido debe tener al menos 4 caracteres alfanuméricos.",
        "order_number_empty": "El número de pedido no puede estar vacío.",
        "description_min_length": "La descripción debe tener al menos 10 caracteres.",
        "summary_min_key_points": "El resumen debe tener al menos un punto clave.",
        "message_empty": "El contenido del mensaje no puede estar vacío.",
        "invalid_role": "Rol de mensaje inválido: {role}.",
        "language_empty": "El idioma no puede estar vacío.",
        "unsupported_language": "Código de idioma no soportado '{value}'. Soportados: {supported}.",
        "conversation_already_complete": "La conversación {conversation_id} ya está completa; no se pueden enviar más mensajes.",
        "conversation_not_found": "No se encontró la conversación {conversation_id}.",
        "complete_requires_issue": "No se puede completar una conversación sin un problema extraído completo.",
        "complete_requires_summary": "No se puede completar una conversación sin un resumen con puntos clave.",
        "missing_credential": "El proveedor {provider} requiere una clave de API. Configura {env_var} o pasa api_key explícitamente.",
        "unknown_provider": "Proveedor de LLM no soportado '{provider}'.",
        "speech_processing_failed": "Error en el procesamiento de voz: {message}",
        "audio_processing_failed": "No se pudo procesar el audio: {message}",
        "partial_issue_conversion": "No se puede convertir el problema parcial; campos faltantes: {missing_fields}.",
    },
}


def get_language_code(language: str | None) -> str:
    """Normalize a language identifier to a supported code.

    Accepts both plain codes ("en", "es") and regional variants ("en-US",
    "es-ES", "es-MX"). Unsupported languages fall back to English so callers
    always receive a usable code.
    """
    raw = (language or FALLBACK_LANGUAGE).strip()
    # Use the primary language subtag; ignore region/script/variant suffixes.
    code = raw.lower().split("-")[0]
    return code if code in SUPPORTED_LANGUAGES else FALLBACK_LANGUAGE


def translate_system_prompt(language: str) -> str:
    """Return the translated opening sentence of the system prompt."""
    return _SYSTEM_PROMPT_TRANSLATIONS.get(
        get_language_code(language), _SYSTEM_PROMPT_TRANSLATIONS[FALLBACK_LANGUAGE]
    )


def translate_language_instruction(language: str) -> str:
    """Return the instruction that tells the LLM which language to use."""
    return _LANGUAGE_INSTRUCTIONS.get(
        get_language_code(language), _LANGUAGE_INSTRUCTIONS[FALLBACK_LANGUAGE]
    )


def translate_empathy_message(language: str) -> str:
    """Return the empathy message for frustrated customers in the given language."""
    return _EMPATHY_MESSAGES.get(
        get_language_code(language), _EMPATHY_MESSAGES[FALLBACK_LANGUAGE]
    )


def translate_summary_key_point(language: str, order_number: str) -> str:
    """Return the auto-generated summary key point in the given language."""
    template = _SUMMARY_KEY_POINTS.get(
        get_language_code(language), _SUMMARY_KEY_POINTS[FALLBACK_LANGUAGE]
    )
    return template.format(order_number=order_number)


def translate_category(category: ProblemCategory, language: str) -> str:
    """Return the human-readable category label in the requested language."""
    return _CATEGORIES.get(
        get_language_code(language), _CATEGORIES[FALLBACK_LANGUAGE]
    ).get(category, category.value)


def translate_urgency(urgency: UrgencyLevel, language: str) -> str:
    """Return the human-readable urgency label in the requested language."""
    return _URGENCIES.get(
        get_language_code(language), _URGENCIES[FALLBACK_LANGUAGE]
    ).get(urgency, urgency.value)


def build_translated_labels(
    category: ProblemCategory | None,
    urgency: UrgencyLevel | None,
    language: str,
) -> dict[str, str | None]:
    """Helper to expose translated labels alongside internal enum values."""
    return {
        "category_label": translate_category(category, language) if category else None,
        "urgency_label": translate_urgency(urgency, language) if urgency else None,
    }


def translate_fallback_reply(language: str) -> str:
    """Return a safe fallback reply when the LLM returns an empty response."""
    return _FALLBACK_REPLIES.get(
        get_language_code(language), _FALLBACK_REPLIES[FALLBACK_LANGUAGE]
    )


def translate_llm_connection_error(language: str) -> str:
    """Return the fallback message shown when the LLM provider is unreachable."""
    return _LLM_CONNECTION_ERRORS.get(
        get_language_code(language), _LLM_CONNECTION_ERRORS[FALLBACK_LANGUAGE]
    )


def translate_summary_label_category(language: str) -> str:
    """Return the translated 'Category' label used in auto-generated summaries."""
    return _SUMMARY_LABELS.get(
        get_language_code(language), _SUMMARY_LABELS[FALLBACK_LANGUAGE]
    )["category"]


def translate_summary_label_issue(language: str) -> str:
    """Return the translated 'Issue' label used in auto-generated summaries."""
    return _SUMMARY_LABELS.get(
        get_language_code(language), _SUMMARY_LABELS[FALLBACK_LANGUAGE]
    )["issue"]


def translate_summary_default(language: str) -> str:
    """Return the default summary text when no issue details are available."""
    return _SUMMARY_LABELS.get(
        get_language_code(language), _SUMMARY_LABELS[FALLBACK_LANGUAGE]
    )["default"]


def translate_speech_decode_error(language: str) -> str:
    """Return the translated audio decoding error message."""
    return _SPEECH_DECODE_ERRORS.get(
        get_language_code(language), _SPEECH_DECODE_ERRORS[FALLBACK_LANGUAGE]
    )


def translate_speech_empty_audio(language: str) -> str:
    """Return the translated 'audio is empty' message."""
    return _SPEECH_EMPTY_AUDIO.get(
        get_language_code(language), _SPEECH_EMPTY_AUDIO[FALLBACK_LANGUAGE]
    )


def translate_speech_transcription_failed(language: str) -> str:
    """Return the translated generic transcription failure message."""
    return _SPEECH_TRANSCRIPTION_FAILED.get(
        get_language_code(language), _SPEECH_TRANSCRIPTION_FAILED[FALLBACK_LANGUAGE]
    )


def translate_speech_not_available(language: str) -> str:
    """Return the translated speech-to-text unavailable message."""
    return _SPEECH_NOT_AVAILABLE.get(
        get_language_code(language), _SPEECH_NOT_AVAILABLE[FALLBACK_LANGUAGE]
    )


def translate_tts_not_available(language: str) -> str:
    """Return the translated text-to-speech unavailable message."""
    return _TTS_NOT_AVAILABLE.get(
        get_language_code(language), _TTS_NOT_AVAILABLE[FALLBACK_LANGUAGE]
    )


def translate_empty_synthesis_text(language: str) -> str:
    """Return the translated 'text to synthesize cannot be empty' message."""
    return _EMPTY_SYNTHESIS_TEXT.get(
        get_language_code(language), _EMPTY_SYNTHESIS_TEXT[FALLBACK_LANGUAGE]
    )


def translate_empty_transcription(language: str) -> str:
    """Return the translated empty transcription message."""
    return _EMPTY_TRANSCRIPTION.get(
        get_language_code(language), _EMPTY_TRANSCRIPTION[FALLBACK_LANGUAGE]
    )


def translate_rate_limit_exceeded(language: str) -> str:
    """Return the translated rate-limit message."""
    return _RATE_LIMIT_EXCEEDED.get(
        get_language_code(language), _RATE_LIMIT_EXCEEDED[FALLBACK_LANGUAGE]
    )


def translate_frontend_build_not_found(language: str) -> str:
    """Return the translated frontend build missing message."""
    return _FRONTEND_BUILD_NOT_FOUND.get(
        get_language_code(language), _FRONTEND_BUILD_NOT_FOUND[FALLBACK_LANGUAGE]
    )


def translate_audio_upload_error(key: str, language: str, **kwargs: object) -> str:
    """Return a translated audio upload validation message by key."""
    template = (
        _AUDIO_UPLOAD_ERRORS.get(
            get_language_code(language), _AUDIO_UPLOAD_ERRORS[FALLBACK_LANGUAGE]
        )
        .get(key, key)
    )
    return template.format(**kwargs)


def translate_validation_error(key: str, language: str, **kwargs: object) -> str:
    """Return a translated validation/user-facing error message by key."""
    template = (
        _VALIDATION_ERRORS.get(
            get_language_code(language), _VALIDATION_ERRORS[FALLBACK_LANGUAGE]
        )
        .get(key, key)
    )
    return template.format(**kwargs)


def translate_unsupported_language(value: str, language: str, supported: set[str]) -> str:
    """Return a translated unsupported-language error message."""
    return translate_validation_error(
        "unsupported_language",
        language,
        value=value,
        supported=", ".join(sorted(supported)),
    )


# Mapping from known English error messages to translation keys. Used to
# localize Pydantic / schema validation errors that do not carry a code.
_ERROR_MESSAGE_TO_KEY: dict[str, str] = {
    "Order number must be alphanumeric.": "order_number_alphanumeric",
    "Order number must be at least 4 alphanumeric characters.": "order_number_min_length",
    "Order number cannot be empty.": "order_number_empty",
    "Description must be at least 10 characters.": "description_min_length",
    "Summary must have at least one key point.": "summary_min_key_points",
    "Message content cannot be empty.": "message_empty",
    "Language cannot be empty.": "language_empty",
    "Text to synthesize cannot be empty.": "empty_synthesis_text",
}


def translate_error_message(message: str, language: str, **kwargs: object) -> str:
    """Translate a known English error message to the requested language.

    Falls back to the original message when the message is not recognized.
    """
    key = _ERROR_MESSAGE_TO_KEY.get(message)
    if key is None:
        # Try to localize the unsupported-language message by parsing it.
        if message.startswith("Unsupported language code"):
            return _translate_parsed_unsupported_language(message, language)
        return message
    return translate_validation_error(key, language, **kwargs)


def _translate_parsed_unsupported_language(message: str, language: str) -> str:
    """Best-effort translation for Pydantic's unsupported-language messages."""
    try:
        value_part = message.split("'")[1]
        supported_part = message.split(": ")[-1]
        return translate_unsupported_language(
            value=value_part,
            language=language,
            supported=set(supported_part.split(", ")),
        )
    except IndexError:
        return message


def translate_domain_validation_error(
    message: str,
    code: str | None,
    params: dict[str, Any] | None,
    language: str,
) -> str:
    """Translate a domain ValidationError using its code when available."""
    if code:
        return translate_validation_error(code, language, **(params or {}))
    return translate_error_message(message, language)
