from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    database_url: str
    app_env: Literal["development", "test", "production"] = "development"
    web_origin: str = "http://localhost:5173"
    swagger_enabled: bool = False
    jwt_secret: SecretStr | None = None
    seed_admin_password: SecretStr | None = None
    seed_operador_password: SecretStr | None = None

    @field_validator("jwt_secret")
    @classmethod
    def validar_jwt_secret(cls, valor: SecretStr | None) -> SecretStr | None:
        if valor is not None and len(valor.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("Configure JWT_SECRET com pelo menos 32 bytes.")
        return valor

    @field_validator("database_url")
    @classmethod
    def validar_database_url(cls, valor: str) -> str:
        try:
            url = make_url(valor)
        except ArgumentError as erro:
            raise ValueError("Informe uma URL PostgreSQL válida.") from erro
        if url.drivername not in {"postgresql", "postgresql+psycopg"} or not url.database:
            raise ValueError("Informe a URL de um banco PostgreSQL com psycopg.")
        return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)

    @field_validator("web_origin")
    @classmethod
    def validar_web_origin(cls, valor: str) -> str:
        url = urlsplit(valor)
        _ = url.port
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or valor != f"{url.scheme}://{url.netloc}"
        ):
            raise ValueError("Informe a origem HTTP ou HTTPS da interface, sem barra final.")
        return valor

    @field_validator("swagger_enabled", mode="before")
    @classmethod
    def habilitar_swagger(cls, valor: object) -> bool:
        return valor is True or valor == "true"

    @model_validator(mode="after")
    def exigir_origem_em_producao(self) -> Self:
        if self.app_env == "production" and "web_origin" not in self.model_fields_set:
            raise ValueError("Configure WEB_ORIGIN em produção.")
        return self

    @property
    def publicar_swagger(self) -> bool:
        return self.app_env != "production" or self.swagger_enabled
