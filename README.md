# Курсор · каталог видеокурсов

[![CI](https://github.com/Salli95/Web_project/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Salli95/Web_project/actions/workflows/ci.yml)

Гость выбирает курс, студент смотрит уроки, отмечает прогресс, сохраняет избранное и обсуждает материал. Администратор управляет курсами и загружает видео. Счётчики обновляются через WebSocket, помощник подбирает курсы и отвечает со ссылками на каталог.

## Запуск из пустого каталога

Нужны Git и Docker с Compose v2. В пустой папке выполните три команды. Точка в первой команде указывает на текущий каталог.

```sh
git clone https://github.com/Salli95/Web_project.git .
cp .env.example .env
docker compose up --build
```

Для запуска в фоне замените последнюю команду на `docker compose up --build --wait`. Если работаете с уже загруженной веткой, сохраните свой `.env` и сверьте имена переменных с [.env.example](.env.example). Для локальной проверки этой ветки с чистыми настройками подходит `docker compose --env-file .env.example up --build --wait`. Адрес репозитория выше по умолчанию загружает `main` после слияния PR.

- [Сайт](http://localhost:3000) · [Каталог](http://localhost:3000/courses) · [Вход](http://localhost:3000/login)
- [Swagger](http://localhost:8000/docs) · [GraphQL](http://localhost:8000/graphql) · [Состояние API](http://localhost:8000/health)
- [Публичный стенд](https://course-catalog-final.salli95.win) · [Состояние публичного API](https://course-catalog-final.salli95.win/api/health). Порядок выпуска описан в [HANDOFF.md](HANDOFF.md).

PostgreSQL 18 доступен внутри сети Compose. После его запуска API применяет миграции, заполняет каталог и пересчитывает недостающие векторы. Затем стартует Next.js. В режиме разработки `generate-local` создаёт отдельный случайный ключ в томе `local_keys`. Удаление этого тома завершит действующие сессии. База и видео находятся в `postgres_data` и `videos`. Обычный `docker compose down` сохраняет их.

## Демо-вход только для локальной разработки

| Роль | Email | Пароль |
|---|---|---|
| Администратор | admin@example.com | `admin-demo-password` |
| Студент с прогрессом | aigerim@example.com | `aigerim-demo-pass` |
| Студент с записями | daniyar@example.com | `daniyar-demo-pass` |
| Студент | asel@example.com | `asel-demo-password` |

Первый запуск создаёт 12 курсов, 8 профилей и 10 уроков с видео. Для всех уроков используется короткий [тестовый ролик](api/seed/sample.mp4). Длительность в программе курса задаёт преподаватель. Сессия по умолчанию действует 15 минут.

## Проверки

Запустите из корня проекта на хосте с Python 3.13, когда три сервиса уже готовы. Понадобятся `ENV=development` и `AI_MODE=mock`.

```sh
python -m pip install httpx==0.28.1 websockets==17.4
docker compose exec -T api alembic check
docker compose exec -T api python -m unittest test_advisor
python check_all.py
```

Скрипт использует переменные процесса `API_URL` (по умолчанию `http://localhost:8000`), `WEB_URL` (`http://localhost:3000`) и `MAX_VIDEO_MB` (50). При изменении лимита задайте то же значение на хосте и в API. Внутреннее имя `http://api:8000` использует сервер Next.js. Скрипт создаёт уникальные профили `check-…@example.test` и удаляет пробные курсы, файлы и записи. Удаления профилей в публичном API нет. Для полностью чистого прогона используйте отдельный проект Compose с новыми томами.

Успешная проверка завершается строкой `N of N as expected` и кодом 0. [GitHub Actions](.github/workflows/ci.yml) также выполняет Ruff, `npm ci`, линтер и сборку фронтенда. Аудит зависимостей выполняется командами `pip-audit -r api/requirements.txt` в корне и `npm audit --omit=dev` в `web/`.

## Помощник

В каталоге поиск идёт по названию. Для поиска по смыслу войдите в аккаунт и откройте `/assistant`. Режим `mock` работает локально, без внешних вызовов. Для него подходят `React forms` и `FastAPI Python`.

Для `live` задайте на сервере `AI_MODE=live`, `OPENAI_API_KEY`, `OPENAI_MODEL` и `OPENAI_EMBEDDING_MODEL`. Адрес совместимого провайдера можно указать в `OPENAI_BASE_URL`. Если задан `GEMINI_API_KEY`, эмбеддинги получает Gemini, а модель выбирает `GEMINI_EMBEDDING_MODEL`. На публичном стенде используются `gemini-embedding-2`, `EMBEDDING_DIMENSIONS=3072` и `SEARCH_MIN_SCORE=0.58`. Порог зависит от модели и состава каталога.

Пересоздайте API после изменения настроек. При запуске он обновит устаревшие векторы. Для повторной индексации после сбоя выполните `docker compose exec -T api python reindex.py`. Внешние вызовы могут быть платными. Без обоих ключей в `live` каталог доступен, а три маршрута помощника возвращают 503.

[Архитектура](docs/ARCHITECTURE.md) · [План](docs/PROPOSAL.md) · [Показ на 7 минут](docs/DEMO.md) · [Команда](docs/TEAM.md) · [Журнал](docs/AI_USE.md)
