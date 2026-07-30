from pydantic import BaseModel


class ImageSettings(BaseModel):
    directory_path: str = "images"
    main_size: int = 512
    icon_size: int = 128
    cache_max_age: int = 3600
    max_upload_bytes: int = 20 * 1024 * 1024
