# Deploying to Coolify

Coolify builds `Salli95/Web_project` from `main` using [docker-compose.coolify.yml](docker-compose.coolify.yml). With automatic deployments enabled, merging a release pull request starts the build.

## Before a release

1. Start feature branches from `dev`. Link each issue to a milestone and an owner. Include requirement IDs, the reason for the change and test steps in the pull request.
2. Review changes in `dev` and open a release pull request from `dev` to `main`. Wait for CI and approval from another team member. DevOps uses a merge commit on GitHub to keep the authors' history. GIT-01 rules out direct pushes to `main`.
3. Record the last working commit. Back up the database and videos together and check that you can restore both.

Production uses the `postgres_prod` and `videos_prod` volumes. Keep their names across deployments. The old demo volumes are `postgres_data` and `videos`. The API refuses to start in production if the database contains demo logins.

## Routing

Use `course-catalog-final.salli95.win` for the site and API.

| Path | Service | Proxy settings |
|---|---|---|
| `/` and `/web-api/*` | `web:3000` | Keep `Host` and `X-Forwarded-Proto`. |
| `/api/*` | `api:8000` | Strip `/api` once. Uvicorn uses `/api` as its root path. |
| `/api/ws` | `api:8000/ws` | Forward `Upgrade` and `Origin`. Keep tickets out of logs. |

Keep PostgreSQL on the internal network at `db:5432`. Allow 50 MiB uploads and enough time for a slow connection. Forward `Range`, `Content-Range`, `Content-Length` and `Accept-Ranges` so the player can seek.

## Environment

Set these values in Coolify. Keep secrets out of Git. Compose sets unused credentials to `unused` because Coolify shares the project environment with all three services.

- Set `NEXT_PUBLIC_API_URL=/api` and `NEXT_PUBLIC_WS_URL=wss://course-catalog-final.salli95.win/api/ws` at build time. Rebuild the frontend if the domain changes.
- Set `FRONTEND_ORIGIN=https://course-catalog-final.salli95.win`, `ACCESS_TOKEN_MINUTES=15` and `MAX_VIDEO_MB=50`. Next.js calls `http://api:8000` internally.
- Set `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. Use the same credentials in `DATABASE_URL` with the `postgresql+psycopg` driver and host `db:5432`. URL-encode special characters in the password.
- Generate a random `SECRET_KEY` of at least 32 characters. Set `ADMIN_EMAIL` and a 15–128 character `ADMIN_PASSWORD`. The API creates the first admin on startup. Changing the variable later leaves the existing password in place.

## AI settings

Start with `AI_MODE=mock` for offline use. Live requests may cost money.

For `AI_MODE=live`, set `OPENAI_API_KEY`, `OPENAI_MODEL` and `OPENAI_EMBEDDING_MODEL` on the API. Use `OPENAI_BASE_URL` for a compatible provider. If you set `GEMINI_API_KEY`, the API uses Gemini for embeddings. We tested `GEMINI_EMBEDDING_MODEL=gemini-embedding-2` with `EMBEDDING_DIMENSIONS=3072` and `SEARCH_MIN_SCORE=0.58`. Check the [search examples](docs/DEMO.md#search-examples) again if you change models.

Recreate the API container after changing settings. It updates stale vectors on startup. To retry a failed update, run `python reindex.py` inside the API container.

## Release checks

- Open the catalog over HTTPS and check the HSTS header. Expect `200` from `/api/health` and `404` from `/api/docs`, `/api/redoc` and `/api/openapi.json`. GraphQL introspection should fail.
- Check that demo sign-in returns `401`. Sign in as admin and check live counts in two windows.
- In a test course, upload a video at the size limit. Seek during playback and check for `206`. Confirm that the video still plays after the next deployment. Run `check_all.py` only in an isolated development environment.

If a release fails, pause deployments and save logs with secrets removed. Check whether the previous version can read the current schema before opening a revert pull request. If it cannot, restore the database and matching videos in a separate environment and test them before switching traffic.
