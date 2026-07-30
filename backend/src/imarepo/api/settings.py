from pydantic import BaseModel

from imarepo.api.auth.settings import AuthSettings
from imarepo.common.repositories.settings import ImageSettings
from imarepo.common.settings.yaml_settings import YamlSettings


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


class Settings(YamlSettings):
    image_service: ImageServiceSettings = ImageServiceSettings()


settings = Settings().image_service
