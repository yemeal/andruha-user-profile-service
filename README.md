<div align="center">

# Andruha User Profile Service

Профили, пользовательские настройки и приватность в Andruha.

![Python](https://img.shields.io/badge/Python_3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Valkey](https://img.shields.io/badge/Valkey-3643BA)

</div>

---

## Предметная область

- Хранит профиль пользователя, выдаёт публичные данные с учётом приватности и поддерживает поиск по имени пользователя.
- Хранит пользовательские настройки, включая язык, тему и параметры приватности.
- По внутреннему запросу Identity при регистрации создаёт профиль и настройки в одной транзакции. При чтении возвращает существующие данные.

## Локальная разработка

### В составе Andruha

Из корня Andruha с инициализированными субмодулями и Docker Compose v2 [подготовьте общий `.env` и ключи](https://github.com/yemeal/andruha-messenger/blob/main/docs/local-development.md). Затем запустите сервис со своим PostgreSQL и Valkey.

```powershell
docker compose up -d --build --wait user-profile-service
docker compose ps user-profile-service
```

Compose применяет миграции перед запуском HTTP API на порту `8002` во внутренней сети. Публичный трафик проходит через API Gateway при запуске общего стенда.

### HTTP API на хосте

Нужны Python 3.14, `uv`, доступный с хоста PostgreSQL и публичный RSA-ключ Identity. Из корня сервиса возьмите [`.env.example`](.env.example) за основу своего `.env` и проверьте настройки.

- Укажите подключение к PostgreSQL в `DATABASE_URL` (схема `postgresql+asyncpg`) или в переменных `POSTGRES_*`. Для кеша идемпотентности укажите адрес Valkey в `REDIS_HOST` и `REDIS_PORT`.
- Задайте `JWT_PUBLIC_KEYS` как JSON-словарь из идентификатора ключа Identity в путь к файлу PEM. `JWT_ISSUER` и `JWT_AUDIENCE` должны совпадать с параметрами токена.
- Для создания профиля по запросу Identity укажите `INTERNAL_API_TOKEN`, совпадающий с `PROFILE_SERVICE_TOKEN` Identity.

```powershell
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn --app-dir src --factory app.entrypoints.http.main:create_app --host 127.0.0.1 --port 8002 --reload
```

Проверьте `http://127.0.0.1:8002/health/ready` из другого терминала. Готовность требует настроенной проверки JWT и доступа к таблицам PostgreSQL. При сбое подключения сервис отвечает `503` на проверку готовности и операции с БД. После восстановления PostgreSQL сервис снова готов без перезапуска. Valkey ускоряет идемпотентные записи.

### Контейнер отдельно

Возьмите `.env.example` за основу для `.env`. Укажите адреса PostgreSQL и Valkey в сети `andruha-local`. Пропишите путь к публичному ключу внутри `/run/keys` в `JWT_PUBLIC_KEYS`. Укажите абсолютный путь к локальному каталогу с этим ключом в `ANDRUHA_KEYS_DIR`.

```powershell
docker buildx bake -f compose.build.yml --load --set user-profile-service.tags=andruha/user-profile-service:local user-profile-service
docker run --rm --network andruha-local --env-file .env -e RUN_MIGRATIONS=true --mount "type=bind,source=${env:ANDRUHA_KEYS_DIR},target=/run/keys,readonly" -p 127.0.0.1:8002:8002 andruha/user-profile-service:local
```

Контейнер применит миграции Alembic перед запуском HTTP. Используйте порт, заданный через `PORT`.

## Проверки

```powershell
uv run prek run --all-files
uv run pytest tests/unit -q
uv run pytest tests/integration -q
```

Для полной интеграционной проверки настройте выделенные PostgreSQL и Valkey по [инструкции](docs/postgres-infrastructure.md#real-integration-tests).

## Документация

Порядок сборки, проверки и публикации пилотного образа описан в [руководстве по CI/CD v2](docs/ci-pilot.md).

- [HTTP API профилей и настроек](src/app/entrypoints/http/README.md).
- [PostgreSQL, миграции и интеграционные тесты](docs/postgres-infrastructure.md).
- [Документация Andruha](https://github.com/yemeal/andruha-messenger/tree/main/docs) — общий запуск, архитектура и межсервисные контракты.
