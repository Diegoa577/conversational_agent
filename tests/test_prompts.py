from src.utils.prompts import build_system_prompt, build_user_prompt


class TestBuildSystemPrompt:
    def test_english_prompt_contains_collection_schema(self):
        prompt = build_system_prompt("en")
        assert "customer support agent" in prompt.lower()
        assert '"reply": "string"' in prompt
        assert '"sentiment": "string"' in prompt

    def test_spanish_prompt_contains_language_instruction(self):
        prompt = build_system_prompt("es")
        assert "Responde al cliente en español" in prompt

    def test_unsupported_language_falls_back_to_english(self):
        prompt = build_system_prompt("xx")
        assert "Respond to the customer in English" in prompt


class TestBuildUserPrompt:
    def test_build_user_prompt_with_history(self):
        history = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello"},
        ]
        prompt = build_user_prompt(history, None)
        assert "User: Hi" in prompt
        assert "Assistant: Hello" in prompt
        assert "Assistant:" in prompt

    def test_build_user_prompt_with_knowledge_context(self):
        history = [{"role": "user", "content": "Refund policy?"}]
        prompt = build_user_prompt(history, "Refunds take 5 days.")
        assert "Knowledge-base context:" in prompt
        assert "Refunds take 5 days." in prompt
