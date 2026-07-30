import asyncio
from logging import getLogger

from google import genai
from google.genai import types

from imagen.common.clients.gemini_image.settings import GeminiSettings

logger = getLogger(__name__)


class GeminiApiKeyMissing(Exception):
    pass


def build_client(settings: GeminiSettings) -> genai.Client:
    if settings.api_key is None:
        raise GeminiApiKeyMissing("Gemini API key is not set")
    return genai.Client(api_key=settings.api_key.get_secret_value())


def build_config(
    settings: GeminiSettings, system_prompt: str
) -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        temperature=settings.temperature,
        max_output_tokens=settings.max_output_tokens,
        top_p=settings.top_p,
        thinking_config=types.ThinkingConfig(
            thinking_level=types.ThinkingLevel(settings.thinking_level)
        ),
        image_config=types.ImageConfig(
            aspect_ratio=settings.aspect_ratio,
            image_size=settings.image_size,
        ),
        response_modalities=["IMAGE"],
        system_instruction=[types.Part.from_text(text=system_prompt)],
    )


class ImageGenerator:
    def __init__(self, settings: GeminiSettings, system_prompt: str) -> None:
        self._settings = settings
        self._system_prompt = system_prompt
        self._client: genai.Client | None = None

    def _generate_sync(self, prompt: str) -> bytes:
        if self._client is None:
            self._client = build_client(self._settings)
        content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)],
        )
        for chunk in self._client.models.generate_content_stream(
            model=self._settings.model,
            contents=content,
            config=build_config(self._settings, self._system_prompt),
        ):
            if chunk.parts is None:
                continue
            part = chunk.parts[0]
            if part.inline_data and part.inline_data.data:
                return part.inline_data.data
        raise RuntimeError("Gemini returned no generated images")

    async def generate(self, prompt: str) -> bytes:
        logger.debug(f"Generating image with prompt: {prompt[:80]}...")
        return await asyncio.to_thread(self._generate_sync, prompt)
