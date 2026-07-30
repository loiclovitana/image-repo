from pydantic import BaseModel

from imagen.api.auth.settings import AuthSettings
from imagen.common.clients.gemini_image import GeminiSettings
from imagen.common.settings.yaml_settings import YamlSettings
from imagen.generation.settings import GenerationSettings, ImageSettings


class ServerSettings(BaseModel):
    log_level: str = "INFO"
    host: str = "localhost"
    port: int = 8300
    reload: bool = False
    workers: int = 1
    timeout_keep_alive: int = 30
    root_path: str = ""
    cors_origins: list[str] = []
    auth: AuthSettings = AuthSettings()


class ImageServiceSettings(YamlSettings):
    server: ServerSettings = ServerSettings()
    images: ImageSettings = ImageSettings()
    generation: GenerationSettings = GenerationSettings()
    gemini: GeminiSettings = GeminiSettings()


class Settings(YamlSettings):
    image_service: ImageServiceSettings = ImageServiceSettings()


settings = Settings().image_service
