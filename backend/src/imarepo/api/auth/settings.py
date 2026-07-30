from pydantic import BaseModel, SecretStr


class AuthSettings(BaseModel):
    token: SecretStr | None = None
