# Video course catalog

[![CI](https://github.com/Salli95/Web_project/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Salli95/Web_project/actions/workflows/ci.yml)

Browse the [live catalog](https://course-catalog-final.salli95.win/courses) and open a course to see its lessons. Students can enroll, watch videos, track progress and leave comments. Admins manage courses and upload videos.

## Run locally

You need Git and Docker with Compose v2. Run these three commands in an empty folder.

```sh
git clone https://github.com/Salli95/Web_project.git .
cp .env.example .env
docker compose up --build
```

The first run sets up PostgreSQL and adds 12 courses, 8 student profiles and 10 video lessons. Open the [catalog](http://localhost:3000/courses) or the [sign-in page](http://localhost:3000/login). The API runs on port 8000 with [Swagger](http://localhost:8000/docs), [GraphQL](http://localhost:8000/graphql) and a [health check](http://localhost:8000/health).

To try the changes on `dev` before release, add `--branch dev` after `git clone` in the first command. Stop the app with `docker compose down`. The database and videos stay in Docker volumes.

## Local accounts

| Account | Email | Password |
|---|---|---|
| Admin | admin@example.com | `admin-demo-password` |
| Student with two lessons complete | aigerim@example.com | `aigerim-demo-pass` |
| Student enrolled in three courses | daniyar@example.com | `daniyar-demo-pass` |
| Student enrolled in AI and LLM Integration | asel@example.com | `asel-demo-password` |

These accounts work only on the local setup. To see how progress works, sign in as Aigerim and open [My courses](http://localhost:3000/my-courses). Modern Frontend starts at 50%. All demo lessons use the same [six-second clip](api/seed/sample.mp4).

## Search

The catalog searches course titles. Sign in and open the [assistant](http://localhost:3000/assistant) to search by topic, get recommendations or ask a question. The default `mock` mode works offline. Try `FastAPI Python`. For live search, see [provider settings](HANDOFF.md#ai-settings).

## Run the checks

Keep the app running. In a second terminal, use Python 3.13 from the project root with the default `development` and `mock` settings.

```sh
python -m pip install httpx==0.28.1 websockets==17.4
docker compose exec -T api alembic check
docker compose exec -T api python -m unittest test_advisor
python check_all.py
```

A passing run ends with `N of N as expected` and exits with code 0. The script creates test accounts and removes its test courses and videos. Test accounts remain in the local database. If you change ports or the upload limit, set `API_URL`, `WEB_URL` and `MAX_VIDEO_MB` in the test terminal to match.

## Project notes

- [Project plan](docs/PROPOSAL.md) and [team roles](docs/TEAM.md)
- [Architecture and permissions](docs/ARCHITECTURE.md)
- [Seven-minute demo](docs/DEMO.md)
- [How we used AI](docs/AI_USE.md)
- [Frontend setup](web/FRONTEND.md) and [deployment](HANDOFF.md)
