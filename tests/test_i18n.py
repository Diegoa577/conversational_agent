from src.domain.value_objects import ProblemCategory, UrgencyLevel
from src.utils.i18n import (
    FALLBACK_LANGUAGE,
    SUPPORTED_LANGUAGES,
    build_translated_labels,
    detect_language,
    get_language_code,
    translate_audio_upload_error,
    translate_category,
    translate_domain_validation_error,
    translate_empathy_message,
    translate_empty_synthesis_text,
    translate_empty_transcription,
    translate_error_message,
    translate_fallback_reply,
    translate_frontend_build_not_found,
    translate_language_instruction,
    translate_llm_connection_error,
    translate_rate_limit_exceeded,
    translate_speech_decode_error,
    translate_speech_empty_audio,
    translate_speech_not_available,
    translate_speech_transcription_failed,
    translate_summary_default,
    translate_summary_key_point,
    translate_summary_label_category,
    translate_summary_label_issue,
    translate_system_prompt,
    translate_tts_not_available,
    translate_unsupported_language,
    translate_urgency,
    translate_validation_error,
)


class TestDetectLanguage:
    def test_detects_english(self):
        assert detect_language("My order arrived late") == "en"

    def test_detects_spanish(self):
        assert detect_language("Mi pedido llegó tarde") == "es"

    def test_unsupported_language_falls_back_to_english(self):
        assert detect_language("Moja paczka jest późna") == FALLBACK_LANGUAGE

    def test_empty_text_falls_back_to_english(self):
        assert detect_language("") == FALLBACK_LANGUAGE
        assert detect_language("   ") == FALLBACK_LANGUAGE


class TestGetLanguageCode:
    def test_returns_supported_code(self):
        assert get_language_code("es") == "es"

    def test_normalizes_case(self):
        assert get_language_code("ES") == "es"

    def test_fallback_for_unsupported(self):
        assert get_language_code("xx") == FALLBACK_LANGUAGE

    def test_fallback_for_none(self):
        assert get_language_code(None) == FALLBACK_LANGUAGE

    def test_normalizes_regional_spanish_codes(self):
        assert get_language_code("es-ES") == "es"
        assert get_language_code("es-MX") == "es"
        assert get_language_code("es-AR") == "es"

    def test_normalizes_regional_english_codes(self):
        assert get_language_code("en-US") == "en"
        assert get_language_code("en-GB") == "en"
        assert get_language_code("en-AU") == "en"

    def test_regional_code_with_unsupported_primary_language_falls_back(self):
        assert get_language_code("fr-FR") == FALLBACK_LANGUAGE
        assert get_language_code("de-DE") == FALLBACK_LANGUAGE


class TestTranslations:
    def test_translate_system_prompt_english(self):
        assert "customer support agent" in translate_system_prompt("en").lower()

    def test_translate_system_prompt_spanish(self):
        text = translate_system_prompt("es").lower()
        assert "agente" in text or "atención" in text

    def test_translate_language_instruction_spanish(self):
        assert "español" in translate_language_instruction("es").lower()

    def test_translate_empathy_message_spanish(self):
        text = translate_empathy_message("es").lower()
        assert "frustrante" in text
        assert "ayudarte" in text

    def test_translate_category(self):
        assert translate_category(ProblemCategory.REFUND, "en") == "refund"
        assert translate_category(ProblemCategory.REFUND, "es") == "reembolso"

    def test_translate_urgency(self):
        assert translate_urgency(UrgencyLevel.HIGH, "en") == "high"
        assert translate_urgency(UrgencyLevel.HIGH, "es") == "alta"

    def test_translate_unsupported_language_uses_fallback(self):
        assert translate_category(ProblemCategory.OTHER, "xx") == "other"
        assert translate_urgency(UrgencyLevel.LOW, "xx") == "low"

    def test_build_translated_labels(self):
        labels = build_translated_labels(
            category=ProblemCategory.DELIVERY,
            urgency=UrgencyLevel.MEDIUM,
            language="es",
        )
        assert labels["category_label"] == "envío"
        assert labels["urgency_label"] == "media"

    def test_supported_languages_set(self):
        assert {"en", "es"}.issubset(SUPPORTED_LANGUAGES)


class TestFallbackTranslations:
    def test_translate_fallback_reply_english(self):
        text = translate_fallback_reply("en").lower()
        assert "sorry" in text
        assert "rephrase" in text

    def test_translate_fallback_reply_spanish(self):
        text = translate_fallback_reply("es").lower()
        assert "lo siento" in text
        assert "reformular" in text

    def test_translate_llm_connection_error_english(self):
        text = translate_llm_connection_error("en").lower()
        assert "trouble connecting" in text

    def test_translate_llm_connection_error_spanish(self):
        text = translate_llm_connection_error("es").lower()
        assert "problemas" in text


class TestSummaryTranslations:
    def test_translate_summary_key_point(self):
        assert "order" in translate_summary_key_point("en", "ORD123").lower()
        assert "pedido" in translate_summary_key_point("es", "ORD123").lower()

    def test_translate_summary_labels(self):
        assert translate_summary_label_category("en") == "Category"
        assert translate_summary_label_category("es") == "Categoría"
        assert translate_summary_label_issue("en") == "Issue"
        assert translate_summary_label_issue("es") == "Problema"

    def test_translate_summary_default(self):
        assert "support" in translate_summary_default("en").lower()
        assert "atención" in translate_summary_default("es").lower()


class TestSpeechTranslations:
    def test_translate_speech_decode_error(self):
        assert "decode" in translate_speech_decode_error("en").lower()
        assert "decodificar" in translate_speech_decode_error("es").lower()

    def test_translate_speech_empty_audio(self):
        assert "empty" in translate_speech_empty_audio("en").lower()
        assert "vacío" in translate_speech_empty_audio("es").lower()

    def test_translate_speech_transcription_failed(self):
        assert "transcribe" in translate_speech_transcription_failed("en").lower()
        assert "transcribir" in translate_speech_transcription_failed("es").lower()

    def test_translate_speech_not_available(self):
        assert "speech-to-text" in translate_speech_not_available("en").lower()
        assert "voz a texto" in translate_speech_not_available("es").lower()

    def test_translate_tts_not_available(self):
        assert "text-to-speech" in translate_tts_not_available("en").lower()
        assert "texto a voz" in translate_tts_not_available("es").lower()

    def test_translate_empty_synthesis_text(self):
        assert "synthesize" in translate_empty_synthesis_text("en").lower()
        assert "sintetizar" in translate_empty_synthesis_text("es").lower()

    def test_translate_empty_transcription(self):
        assert "transcribe" in translate_empty_transcription("en").lower()
        assert "transcribir" in translate_empty_transcription("es").lower()


class TestErrorTranslations:
    def test_translate_rate_limit_exceeded(self):
        assert "rate limit" in translate_rate_limit_exceeded("en").lower()
        assert "límite" in translate_rate_limit_exceeded("es").lower()

    def test_translate_frontend_build_not_found(self):
        assert "frontend build" in translate_frontend_build_not_found("en").lower()
        assert "compilación" in translate_frontend_build_not_found("es").lower()

    def test_translate_unsupported_language(self):
        text = translate_unsupported_language("fr", "es", SUPPORTED_LANGUAGES)
        assert "fr" in text
        assert "es" in text

    def test_translate_audio_upload_error(self):
        assert "content type" in translate_audio_upload_error(
            "missing_content_type", "en"
        ).lower()
        assert "tipo de contenido" in translate_audio_upload_error(
            "missing_content_type", "es"
        ).lower()

    def test_translate_validation_error(self):
        assert "order number" in translate_validation_error(
            "order_number_min_length", "en"
        ).lower()
        assert "pedido" in translate_validation_error(
            "order_number_min_length", "es"
        ).lower()

    def test_translate_error_message_known_key(self):
        assert "alphanumeric" in translate_error_message(
            "Order number must be alphanumeric.", "en"
        ).lower()
        assert "alfanumérico" in translate_error_message(
            "Order number must be alphanumeric.", "es"
        ).lower()

    def test_translate_error_message_unknown_returns_original(self):
        assert translate_error_message("some unknown message", "es") == "some unknown message"

    def test_translate_domain_validation_error_uses_code(self):
        exc = translate_domain_validation_error(
            message="Order number must be alphanumeric.",
            code="order_number_alphanumeric",
            params={},
            language="es",
        )
        assert "alfanumérico" in exc.lower()

    def test_translate_domain_validation_error_falls_back_to_message(self):
        exc = translate_domain_validation_error(
            message="Order number must be alphanumeric.",
            code=None,
            params={},
            language="es",
        )
        assert "alfanumérico" in exc.lower()
