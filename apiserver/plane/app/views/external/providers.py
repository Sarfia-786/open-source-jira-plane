"""Text-only providers. Credentials always go to a fixed host in a header."""

import os
from dataclasses import dataclass, field

import requests

from plane.db.models import AIProviderSetting
from plane.license.utils.encryption import decrypt_data
from plane.license.utils.instance_value import get_configuration_value

MAX_TOKENS = 4096


class ProviderError(Exception):
    """Only these local error messages may be shown to clients."""

    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class TextProvider:
    model: str
    key: str = field(repr=False)
    source: str

    def metadata(self):
        return {"provider": self.provider, "model": self.model, "source": self.source}

    def generate(self, prompt):
        url, headers, payload = self.build_request(prompt)
        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=(3, 25),
                allow_redirects=False,
            )
            if response.status_code == 429:
                raise ProviderError(
                    "The AI provider is rate limited. Try again later.", 429
                )
            if response.status_code in (400, 401, 403, 404):
                raise ProviderError(
                    "The AI provider rejected the request. Check the key, model and input."
                )
            if response.status_code != 200:
                raise ProviderError("The AI provider is unavailable. Try again later.")
            text = self.parse(response.json())
            if isinstance(text, str) and text.strip():
                return text.strip()
        except requests.Timeout:
            raise ProviderError("The AI provider timed out. Try again.", 504) from None
        except requests.RequestException:
            raise ProviderError(
                "Could not get a response from the AI provider."
            ) from None
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            pass
        raise ProviderError("The AI provider did not return usable text.")


class OpenAIProvider(TextProvider):
    provider = AIProviderSetting.Provider.OPENAI
    default_model = "gpt-4.1-mini"

    def build_request(self, prompt):
        return (
            "https://api.openai.com/v1/chat/completions",
            {"Authorization": f"Bearer {self.key}"},
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_completion_tokens": MAX_TOKENS,
            },
        )

    def parse(self, data):
        return data["choices"][0]["message"]["content"]


class AnthropicProvider(TextProvider):
    provider = AIProviderSetting.Provider.ANTHROPIC
    default_model = "claude-haiku-4-5"

    def build_request(self, prompt):
        return (
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": MAX_TOKENS,
            },
        )

    def parse(self, data):
        return "\n".join(
            part["text"] for part in data["content"] if part["type"] == "text"
        )


class GeminiProvider(TextProvider):
    provider = AIProviderSetting.Provider.GEMINI
    default_model = "gemini-3.6-flash"

    def build_request(self, prompt):
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            {"x-goog-api-key": self.key},
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": MAX_TOKENS},
            },
        )

    def parse(self, data):
        parts = data["candidates"][0]["content"]["parts"]
        return "\n".join(
            part["text"] for part in parts if "text" in part and not part.get("thought")
        )


PROVIDERS = {
    cls.provider: cls for cls in (OpenAIProvider, AnthropicProvider, GeminiProvider)
}


def resolve_provider(user, workspace):
    # Never retry a failed request with another account or provider.
    for scope, owner in (
        ("personal", {"user": user}),
        ("workspace", {"workspace": workspace}),
    ):
        setting = AIProviderSetting.objects.filter(**owner).first()
        if setting:
            return PROVIDERS[setting.provider](
                setting.model, decrypt_data(setting.encrypted_key), scope
            )

    key, model = get_configuration_value(
        [
            {"key": "OPENAI_API_KEY", "default": os.environ.get("OPENAI_API_KEY")},
            {
                "key": "GPT_ENGINE",
                "default": os.environ.get("GPT_ENGINE", OpenAIProvider.default_model),
            },
        ]
    )
    if key and key.strip() not in ("", "sk-", "1") and model:
        return OpenAIProvider(model, key.strip(), "instance")
    return None
