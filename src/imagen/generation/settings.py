from typing import Literal

from pydantic import BaseModel

DEFAULT_SYSTEM_PROMPT = """Fill the entire canvas.
The art style is a mix of high-detail comic book art and 2D cel-shading with thick, clean outlines and an adventurous atmosphere
Absolutely no text, no words, no letters. No circular frames, no borders, no white canvas edges."""


class ImageSettings(BaseModel):
    directory_path: str = "images"
    main_size: int = 512
    icon_size: int = 128
    cache_max_age: int = 3600
    max_upload_bytes: int = 20 * 1024 * 1024


class GenerationSettings(BaseModel):
    mode: Literal["interactive", "batch"] = "interactive"
    concurrency: int = 4
    batch_size: int = 20
    poll_interval_seconds: float = 60.0
    state_directory_path: str = ".jobs"
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
