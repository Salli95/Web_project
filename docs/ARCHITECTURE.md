# Architecture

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

Next.js reads the JWT from an `HttpOnly` cookie and sends it to FastAPI as a bearer token. FastAPI checks the user's role and ownership. Strawberry DataLoader batches related GraphQL reads to avoid one query per course. [Alembic migrations](../api/alembic/versions/) define the schema.

The catalog filter changes the URL in the browser. Next.js reads the public catalog on the server. FastAPI also permits public GET requests from the configured frontend origin. Catalog, enrollment, lesson, statistics, favorites and comment lists use `page` and `page_size` (default 20, maximum 100). Next.js retrieves all pages when the screen needs the full list. Search and similar courses have their own `limit`.

The UI uses Lucide for consistent SVG icons and class-variance-authority to share button styles across shadcn components. The official OpenAI SDK handles both generation and embeddings through separately configured endpoints.

## Permissions

Protected REST routes return `401` without a valid token. Only admins see drafts and file details in lesson lists.

| Who | REST and WebSocket |
|---|---|
| Anyone | `GET /health`, `POST /auth/register`, `POST /auth/login` |
| Anyone | `GET /courses`, `GET /courses/{id}`, `GET /stats/courses`, `GET /courses/{id}/lessons`, `GET /courses/{id}/similar` |
| Signed in | `GET /me`, `POST /courses/{id}/like`, `GET /courses/{id}/progress` |
| Signed in | `GET /search`, `POST /ai/recommend`, `POST /ai/ask`, `POST /ws/ticket`, `GET /ws` with a ticket |
| Owner or admin | `GET /students/{id}`, `GET /students/{id}/enrollments`, `POST /enrollments`, `DELETE /enrollments/{id}` |
| Admin | `POST /students`, `GET /enrollments`, `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}` |
| Admin | `POST /courses/{id}/lessons`, `PUT /lessons/{id}`, `DELETE /lessons/{id}`, `PUT /lessons/{id}/video` |
| Enrolled student or admin, anyone signed in for previews | `GET /lessons/{id}`, `GET /lessons/{id}/video`, `GET /lessons/{id}/comments` |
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

## Design decisions

| Choice | Why | Alternative and trade-off |
|---|---|---|
| Return `403` for another student's records. | Clients can distinguish denied access from a missing record. | A blanket `404` hides that distinction. We use it for drafts so only admins can discover them. |
| Count failed logins in memory per email. Five failures in 15 minutes trigger `429` on the next attempt. | One worker needs no extra service. Anyone who knows an email can temporarily lock it out. | Two workers count separately. A shared Redis counter would enforce one limit across both. |
| Next.js exchanges the JWT for a single-use, 30-second WebSocket ticket. FastAPI checks `Origin`. | Browser WebSockets cannot set a bearer header. | A JWT in the URL could leak through proxy logs and remain usable until expiry. |
| Broadcast committed changes to sockets in the API process. | One worker can reach every connected client. | With two workers, clients miss changes on the other worker. PostgreSQL `LISTEN/NOTIFY` could relay them. |
| Store vectors as PostgreSQL `real[]` and calculate cosine similarity in Python. | Scanning 12 courses is cheap. | A pgvector index would speed up larger searches but requires an extension. |
| Stream raw uploads through a Next.js Route Handler outside `proxy.ts`. FastAPI checks admin access and saves files in the `videos` volume at `VIDEO_DIR` (50 MiB default upload limit). | This avoids the 1 MB Server Action and 10 MB proxy limits. HTTP Range supports seeking (`206`, or `416` for invalid ranges). | Storing videos in PostgreSQL enlarges backups. Separate hosts cannot see each other's local files and would need shared storage. |

### Search threshold

On the 12 seed courses, `SEARCH_MIN_SCORE=0.25` keeps short queries and drops the unrelated one. These are the best scores from the 512-dimensional mock model.

| Query | Score |
|---|---:|
| React forms | 0.487 |
| FastAPI Python | 0.487 |
| SQLAlchemy Alembic | 0.378 |
| beginner | 0.258 |
| paleobotany oceanography volcanology meteorology | 0.115 |

For `gemini-embedding-2` (3,072 dimensions), the three Russian queries in [the demo](DEMO.md) scored 0.655–0.684 on their target courses. Two unrelated queries peaked at 0.508. We chose 0.58 between those groups. A score above the threshold does not guarantee relevance. For example, the broad query “Хранение и обработка данных” returned Scaling Web Backends at 0.583, while “проектирование таблиц и связей между ними” found PostgreSQL at 0.623.

Each row stores the embedding model and a hash of the title, description and level. Search skips stale rows. Migration 0007 rejects empty vectors. Startup reindexes missing or stale rows, including vectors with the wrong length. A provider outage during indexing leaves saved course data intact. Run `python reindex.py` in the API container after recovery.

## Limits

- Sessions expire after 15 minutes. There is no token refresh or revocation, email verification, password reset or two-factor login.
- Users can like a course more than once.
- One API worker serves original MP4 and WebM files from local disk. There are no other uploads, transcoding, cloud storage or CDN.
- The web app has no payments, email delivery, translations or native mobile client.
