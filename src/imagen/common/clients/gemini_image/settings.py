from pydantic import BaseModel, SecretStr


class GeminiSettings(BaseModel):
    api_key: SecretStr | None = None
    model: str = "gemini-3.1-flash-image-preview"
    temperature: float = 1.0
    max_output_tokens: int = 65536
    top_p: float = 0.95
    thinking_level: str = "minimal"
    aspect_ratio: str = "1:1"
    image_size: str = "1K"
