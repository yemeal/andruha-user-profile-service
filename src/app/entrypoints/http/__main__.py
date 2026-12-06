"""Запуск HTTP-сервера в контейнере."""

import os
import subprocess

import uvicorn

from app.core.settings import get_settings


def main() -> None:
    """Запускает Uvicorn на адресе из настроек сервиса."""
    if os.getenv("RUN_MIGRATIONS") == "true":
        subprocess.run(["alembic", "upgrade", "head"], check=True)
    settings = get_settings().app
    uvicorn.run(
        "app.entrypoints.http.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
    )


if __name__ == "__main__":
    main()
