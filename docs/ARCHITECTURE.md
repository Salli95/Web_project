# Architecture

Next.js serves the pages. FastAPI checks permissions and reads PostgreSQL. The browser connects to FastAPI over WebSocket for live course counts.

```mermaid
flowchart LR
    Browser -->|Pages and video| Web[Next.js]
    Browser -->|WebSocket with ticket| API[FastAPI]
    Web -->|REST and GraphQL| API
    API --> DB[(PostgreSQL 18)]
    API --> Files[(Video volume)]
    API --> AI[Local mock or live provider]
```

```mermaid
erDiagram
    STUDENTS |o--o| USERS : account
    STUDENTS ||--o{ ENROLLMENTS : makes
    COURSES ||--o{ ENROLLMENTS : accepts
    COURSES ||--o{ LESSONS : contains
    STUDENTS ||--o{ LESSON_PROGRESS : records
    LESSONS ||--o{ LESSON_PROGRESS : tracks
    COURSES ||--o| COURSE_EMBEDDINGS : has
    STUDENTS ||--o{ FAVORITES : saves
    COURSES ||--o{ FAVORITES : appears_in
    STUDENTS ||--o{ LESSON_COMMENTS : writes
    LESSONS ||--o{ LESSON_COMMENTS : contains
```

## How a request works

- Changing a filter updates the URL. Next.js asks the API for that page of courses. Most lists start at 20 items and allow up to 100 per page.
- Next.js reads the JWT from the `HttpOnly` session cookie and sends it to FastAPI as a bearer token. FastAPI checks the role and the owner of the record.
- My courses uses one GraphQL query. Strawberry DataLoader fetches related rows in batches. In our tests, one enrollment and five enrollments both took six SQL queries.
- [Alembic](../api/alembic/versions/) manages the schema. Videos live in a Docker volume. Each lesson stores the file key, type and size.

We use Lucide for icons, class-variance-authority for shared button styles and the OpenAI SDK for chat and embeddings.

## Permissions

Protected REST routes return `401` without a valid token. Only admins can see drafts and file details. Everyone else gets `404` for a draft.

| Who | REST and WebSocket |
|---|---|
| Anyone | `GET /health`, `POST /auth/register`, `POST /auth/login` |
| Anyone | `GET /courses`, `GET /courses/{id}`, `GET /stats/courses`, `GET /courses/{id}/lessons`, `GET /courses/{id}/similar` |
| Signed in | `GET /me`, `POST /courses/{id}/like`, `GET /courses/{id}/progress` |
| Signed in | `GET /search`, `POST /ai/recommend`, `POST /ai/ask`, `POST /ws/ticket`, `GET /ws` with a ticket |
| Owner or admin | `GET /students/{id}`, `GET /students/{id}/enrollments`, `POST /enrollments`, `DELETE /enrollments/{id}` |
| Admin | `POST /students`, `GET /enrollments`, `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}` |
| Admin | `POST /courses/{id}/lessons`, `PUT /lessons/{id}`, `DELETE /lessons/{id}`, `PUT /lessons/{id}/video` |
| Enrolled students and admins. Any signed-in user for previews. | `GET /lessons/{id}`, `GET /lessons/{id}/video`, `GET /lessons/{id}/comments` |
| Enrolled student | `PUT /lessons/{id}/progress` |
| Student, own list only | `GET /favorites`, `PUT /favorites/{id}`, `DELETE /favorites/{id}` |
| Student with lesson access | `POST /lessons/{id}/comments` |
| Author or admin | `DELETE /comments/{id}` |

| Who | GraphQL |
|---|---|
| Anyone | `courses`, `course`, `Course.enrolledCount`, `Course.lessons`, `Course.lessonsCount`, `Course.durationSeconds` (published lessons only) |
| Signed in | `me`, `likeCourse` |
| Owner or admin | `student`, `Student.email`, `Student.enrollments`, `Enrollment.progress`, `enroll` |
| Admin | `students`, `enrollments`, `Course.enrollments`, `createStudent` |

## Why we made these choices

| Decision | Reason | Alternative |
|---|---|---|
| Return `403` for another student's records. | The app can tell a permission error from a missing record. | `404` would hide whether the record exists. We use it for drafts. |
| Count failed logins per email in memory. | One API process handles all requests. After five failures in 15 minutes, the next attempt gets `429`. | Two processes would count separately. Redis could share the count. Anyone who knows the email can temporarily block sign-in. |
| Use a one-time WebSocket ticket. | Next.js gets a ticket from the API. It expires in 30 seconds. FastAPI also checks `Origin`. | Putting a JWT in the URL could expose it in proxy logs. |
| Send events after the database commits. | One API process can reach all open connections. | With two processes, some clients would miss updates. PostgreSQL `LISTEN/NOTIFY` could pass events between them. |
| Store embeddings as `real[]` and compare them in Python. | Checking 12 courses is quick. | A pgvector index would help with a larger catalog but needs an extension. |
| Stream videos through a Next.js Route Handler outside `proxy.ts`. | This avoids the 1 MB Server Action limit and the 10 MB proxy limit. | Keeping files in the database would make backups larger. Multiple hosts would need shared storage. |

Admins upload MP4 or WebM files up to 50 MiB by default. The API checks the file signature, writes to a temporary file and gives it a random name in `VIDEO_DIR`. Two API instances must share this directory so either can serve a video uploaded through the other. The player uses HTTP Range to seek. A valid range returns `206` and an invalid one returns `416`.

## Search

We chose a cutoff of 0.25 for the local mock model after testing these queries on the 12 sample courses. A short search like `beginner` still finds a course.

| Query | Score |
|---|---:|
| React forms | 0.487 |
| FastAPI Python | 0.487 |
| SQLAlchemy Alembic | 0.378 |
| beginner | 0.258 |
| paleobotany oceanography volcanology meteorology | 0.115 |

In live mode we tested `gemini-embedding-2` with 3,072 dimensions. The three [demo searches](DEMO.md#search-examples) scored 0.696, 0.738 and 0.745 on the expected courses. Two unrelated queries scored at most 0.508. We use 0.58 to leave room for other ways of asking the same question.

The index stores the model and a hash of each course's title, description and level. Search skips stale vectors. The API updates them on startup and after course edits. If the provider is down, the course still saves. Run `python reindex.py` in the API container once the provider is back.

## Limits

Sessions last 15 minutes by default. Users sign in again when a session expires. There is no token refresh, revocation, email verification, password reset or two-factor login. A user can like a course more than once.

We run one API process and serve the original video files. There is no transcoding, CDN, cloud storage or other file upload. The project has no payments, email delivery, UI translations or native mobile app.
