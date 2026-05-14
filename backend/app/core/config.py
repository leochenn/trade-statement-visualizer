from functools import lru_cache
from pathlib import Path

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Trade Statement Visualizer"
    api_prefix: str = "/api"
    data_dir: Path = Path(__file__).resolve().parents[2] / "data"
    database_url: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="TSV_",
        extra="ignore",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url

        return f"sqlite:///{self.data_dir / 'trade_visualizer.dev.sqlite3'}"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
