# Architecture & Design Decisions

The migration chain in `api/alembic` defines the running database. Earlier laboratory measurements are kept in the historical appendix.

## System Overview

| Layer | Directory | Implementation |
|-------|-----------|-----------------------------|
| Frontend | `web/` | Next.js 16 (App Router), React 19, TypeScript (strict), Tailwind CSS, shadcn/ui, student and administrator pages, streaming video proxy; `httpOnly`/`Secure`/`SameSite=Lax` session cookie, `proxy.ts`, `verifySession()` DAL |
| Backend | `api/` | FastAPI, Pydantic v2, Strawberry GraphQL (DataLoader, `userErrors`), `services.py`, Problem Details (`problem.py`), `X-SQL-Queries` (`counter.py`), JWT login (`PyJWT`) with Argon2id (`pwdlib`) |
| Database | `db/` + `api/alembic/` | PostgreSQL, SQLAlchemy 2.x, Alembic (`0001`–`0006`), `psycopg` 3; Lab 6 SQL scripts & experiments in `db/` |

### Shared Configuration

A single `.env` file lives at the repository root (`.env.example` holds the template with no secrets):
- `api/config.py` loads `../.env` relative to itself with `extra="ignore"`.
- `web/next.config.ts` reads only `API_URL`, `FRONTEND_ORIGIN`, and `NEXT_PUBLIC_*` keys from `../.env` so backend secrets never enter Next.js or the browser bundle.

## ER Diagram (Migration `0006`)

```mermaid
erDiagram
    COURSES ||--o{ ENROLLMENTS : "course enrollments"
    STUDENTS ||--o{ ENROLLMENTS : "student enrollments"
    STUDENTS ||--o| USERS : "optional account"
    COURSES ||--o{ LESSONS : "video lessons"
    STUDENTS ||--o{ LESSON_PROGRESS : "completed by"
    LESSONS ||--o{ LESSON_PROGRESS : "progress marks"
    COURSES ||--o| COURSE_EMBEDDINGS : "search vector"
    STUDENTS ||--o{ FAVORITES : "saved courses"
    COURSES ||--o{ FAVORITES : "favorited by"
    LESSONS ||--o{ LESSON_COMMENTS : "lesson thread"
    STUDENTS ||--o{ LESSON_COMMENTS : "written by"

    COURSES {
        text id PK "slug <= 64"
        text title "3..120 chars"
        text description "<= 2000 chars"
        integer credits "> 0"
        boolean is_elective "default false"
        integer likes ">= 0"
        text level "beginner|intermediate|advanced"
    }

    STUDENTS {
        bigint id PK
        text name ">= 2 chars"
        text email UK "lowercase CHECK"
    }

    ENROLLMENTS {
        bigint id PK
        text course_id FK "RESTRICT"
        bigint student_id FK "CASCADE"
        timestamptz enrolled_at
    }

    USERS {
        bigint id PK
        text email UK "lowercase CHECK"
        text password_hash "Argon2id"
        text role "student|admin"
        bigint student_id FK "nullable UK, SET NULL"
    }

    LESSONS {
        bigint id PK
        text course_id FK "CASCADE"
        integer position ">= 1"
        text title "3..120 chars"
        text description "<= 2000 chars"
        integer duration_seconds "1..21600"
        boolean is_preview "default false"
        text video_key UK "nullable UUID filename"
        text video_type "nullable mp4|webm"
        bigint video_size "nullable > 0"
    }

    LESSON_PROGRESS {
        bigint student_id PK_FK "CASCADE"
        bigint lesson_id PK_FK "CASCADE"
        timestamptz completed_at
    }

    COURSE_EMBEDDINGS {
        text course_id PK_FK "CASCADE"
        text model
        text content_hash
        real_array embedding "non-empty real[]"
        timestamptz updated_at
    }

    FAVORITES {
        bigint student_id PK_FK "CASCADE"
        text course_id PK_FK "CASCADE"
        timestamptz created_at
    }

    LESSON_COMMENTS {
        bigint id PK
        bigint lesson_id FK "CASCADE"
        bigint student_id FK "CASCADE"
        text text "1..1000 chars"
        timestamptz created_at
    }
```

### Target System Diagram

```mermaid
flowchart LR
    Browser["Browser"]
    Web["web (Next.js 16)"]
    API["api (FastAPI + GraphQL + WS)"]
    DB["db (PostgreSQL 18)"]
    Vol[("videos volume (VIDEO_DIR)")]
    AI["OpenAI API / mock"]

    Browser -- "HTML, Server Actions, /web-api/* video" --> Web
    Browser -- "public catalog reads" --> API
    Browser -- "WebSocket (/ws?ticket=...)" --> API
    Web -- "Authorization: Bearer JWT (http://api:8000)" --> API
    API --> DB
    API --> Vol
    API --> AI
```

## Permissions Table (Section 5.1 + Extra Features FX-01/FX-02)

| REST route | Access | Extra feature? |
|------------|--------|----------------|
| `GET /health` | all | Core |
| `POST /auth/register`, `POST /auth/login` | all | Core |
| `GET /me` | signed-in | Core |
| `GET /courses`, `GET /courses/{id}`, `GET /stats/courses` | all | Core |
| `POST /courses/{id}/like` | signed-in | Core |
| `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}` | admin | Core |
| `GET /courses/{id}/lessons` | all (public fields + video-only; admin sees drafts + file info) | Core |
| `POST /courses/{id}/lessons`, `PUT /lessons/{id}`, `DELETE /lessons/{id}`, `PUT /lessons/{id}/video` | admin | Core |
| `GET /lessons/{id}`, `GET /lessons/{id}/video` | enrolled, admin; preview - signed-in | Core |
| `PUT /lessons/{id}/progress` | enrolled | Core |
| `GET /courses/{id}/progress` | signed-in | Core |
| `POST /enrollments`, `DELETE /enrollments/{id}` | owner, admin | Core |
| `GET /enrollments`, `POST /students` | admin | Core |
| `GET /students/{id}`, `GET /students/{id}/enrollments` | owner, admin | Core |
| `GET /search`, `POST /ai/recommend`, `POST /ai/ask`, `POST /ws/ticket`, `GET /ws` | signed-in | Core |
| `GET /favorites`, `PUT /favorites/{courseId}`, `DELETE /favorites/{courseId}` | student (own list only) | FX: Favorites (1 pt) |
| `GET /courses/{courseId}/similar` | all | FX: Similar courses (1 pt) |
| `GET /lessons/{lessonId}/comments`, `POST /lessons/{lessonId}/comments` | GET follows lesson access. POST requires a student with lesson access | FX: Lesson comments (1 pt) |
| `DELETE /comments/{id}` | owner, admin | FX: Lesson comments (1 pt) |

### GraphQL and WebSocket

| Operation | Access |
|---|---|
| courses, course, Course.enrolledCount, lessons, lessonsCount, durationSeconds | Public, published lessons and public fields only |
| me, likeCourse | Signed in |
| students, enrollments, Course.enrollments, createStudent | Administrator |
| student, Student.email, Student.enrollments, Enrollment.progress, enroll | Owner or administrator |
| WS ticket and connection | Signed in, exact Origin, one use within 30 seconds |

Lists accept limits from 1 to 100. The depth limit is 5 and the alias limit is 10. Business failures use userErrors. Authorization failures appear in GraphQL errors.

## Known Limitations (Specification Section 2)

- No email confirmation, password recovery, or two-factor authentication.
- No refresh tokens or server-side JWT revocation: tokens expire after 15 minutes (`ACCESS_TOKEN_MINUTES`).
- Likes increment a counter without a per-user uniqueness limit.
- Single API instance only (in-memory login rate limiter, WebSocket registry, and local disk video volume).
- No video transcoding (HLS/adaptive bitrate), CDN, or cloud object storage: MP4/WebM files are stored on server disk in `VIDEO_DIR`.
- No payments, emails, UI translations, or mobile app.

## Architecture Decisions (`DOC-03`: Chosen — Why — Rejected)

1. **`403 Forbidden` vs `404 Not Found` for someone else's objects**
   - **Chosen:** Return **`403 Forbidden`** consistently for unauthorized access to another user's student profile/enrollments (`owner, admin` rows) and unauthorized lesson videos.
   - **Why:** Matches the existing Lab 9 baseline (`api/main.py` and `try_access.py`), makes debugging and automated role-matrix checks unambiguous, and clearly distinguishes "missing resource" (`404`) from "insufficient permission" (`403`).
   - **Rejected:** Returning `404` for all foreign objects. `404` hides object existence (useful against ID enumeration), but diverges from the Lab 9 baseline and makes missing-vs-forbidden harder to diagnose during team integration; we still keep `404` for draft lessons (`video_key IS NULL`) because drafts must appear nonexistent to non-admins per Section 5.1.

2. **Login attempt counter storage and multi-instance behavior (`SEC-03`)**
   - **Chosen:** Thread-safe in-memory sliding-window counter (`LoginRateLimiter` in `api/security.py`, 5 failed attempts per 15 min per normalized email, returning `429` + `Retry-After`).
   - **Why:** Zero extra infrastructure (matches single-process `uvicorn` in `DEP-01`), deterministic and easy to test in `check_all.py`.
   - **Rejected:** Database table for every failed attempt (extra write load per brute-force request) and Redis (extra container not needed for single instance).
   - **Known limitation & multi-instance risk:** Limiting by email alone lets an attacker lock out a known user's address (email DoS), and with 2+ API instances each process holds its own memory so the effective limit multiplies by the instance count. Fix at scale: shared Redis counter combining `(email, IP)`.

3. **WebSocket authentication with one-time tickets (`RT-02`)**
   - **Chosen:** Next.js calls `POST /ws/ticket` with the Bearer JWT from the `httpOnly` cookie; FastAPI returns a `secrets.token_urlsafe(32)` ticket valid for 30 s and single-use; browser connects to `/ws?ticket=...` with `Origin` checked against `FRONTEND_ORIGIN`.
   - **Why:** The browser WebSocket API cannot set custom `Authorization` headers, and putting a JWT in the query string would leak it into server/proxy access logs, browser history, and `Referer` headers.
   - **Rejected:** Putting the JWT in `?token=...` or relaxing the session cookie to JS-readable storage (`localStorage` / non-`httpOnly`).

4. **WebSocket broadcasting with multiple API instances (`RT-01`)**
   - **Chosen:** In-process connection registry inside the single `uvicorn` worker.
   - **Why:** Simple, fast, and aligned with the single-instance deployment (`DEP-01`).
   - **What breaks with 2+ instances & fix:** A client connected to instance A never receives events triggered by a REST write on instance B. Fix at scale: publish committed events via PostgreSQL `LISTEN/NOTIFY` or Redis Pub/Sub so every API instance broadcasts to its local sockets.

5. **Embeddings storage and `SEARCH_MIN_SCORE` calibration (`AI-05`, `AI-06`)**
   - **Chosen:** Store embeddings in PostgreSQL as `real[]` (`ARRAY(REAL)` on existing `postgres:18` image) with cosine similarity computed in Python, alongside `model`, `content_hash`, and `updated_at`.
   - **Why:** Explicitly permitted by spec Section 4, requires zero change to the existing `postgres:18` Docker/Coolify image and volume, and keeps the index in the same transaction system as the catalog.
   - **Rejected:** Switching to `pgvector/pgvector:pg18` right away (avoids disrupting the active Coolify Postgres 18 volume; can be upgraded later if catalog grows large).
   - **Threshold calibration:** With 512 dimensions, the 12 seeded courses and mock-bow-v1, the top scores were 0.459 for `React`, 0.487 for `React forms`, 0.487 for `FastAPI Python` and 0.378 for `SQLAlchemy Alembic`. A single term such as `beginner` can score 0.333. We kept `SEARCH_MIN_SCORE=0.25` to retain short queries. The unrelated query `paleobotany oceanography volcanology meteorology` had no hits above this threshold. A hash collision also returned the QA course at 0.283 for the Alembic query. Mock ranking approximates word overlap. For `live` mode with `gemini-embedding-2` (`EMBEDDING_DIMENSIONS=3072`), the three `DEMO.md` Russian prompts scored `0.6549`–`0.6841` on the expected courses while the two unrelated prompts (`орхидеи` and `paleobotany ...`) peaked at `0.3888` and `0.5078`, so production uses `SEARCH_MIN_SCORE=0.58`.

6. **Video upload, streaming delivery, and multi-instance limits (`VID-03`, `VID-04`, `SEC-14`)**
   - **Chosen:** Raw `PUT /lessons/{id}/video` body read via `request.stream()` after admin check, validated by magic bytes (`ftyp` / `1A 45 DF A3`), stored as `<uuid>.mp4/.webm` in the named Docker volume `videos` (`VIDEO_DIR=/data/videos`), and streamed through a Next.js Route Handler (`/web-api/lessons/[id]/video`, excluded from `proxy.ts` matcher) with HTTP `Range` (`206`/`416`) support.
   - **Why:** Avoids FastAPI buffering `multipart/form-data` before auth, avoids Next.js Server Action 1 MB and `proxy.ts` 10 MB body truncation limits, keeps the JWT hidden from browser JS, and prevents Traefik `/api/*` route collisions.
   - **Rejected:** Storing video bytes in PostgreSQL (bloats DB/backups), `multipart/form-data` + `UploadFile` (accepts full file before `401`), and third-party cloud storage/transcoding (out of scope).
   - **Multi-instance risk:** A local Docker volume is attached to one host/container; with 2+ API instances on different nodes, an upload on node A would return `404 video-not-found` on node B. Fix at scale: shared object storage (S3/R2/MinIO) or a shared network filesystem.

7. **Configuration and failure handling (DEP-02, SEC-10, AI-04)**
   - Local Compose explicitly requests a generated JWT key. The non-root API persists it in a separate named volume. A missing or empty key fails configuration. A shared signing key in source control would be predictable to all clones.
   - In production the platform supplies the key and initial administrator. A database containing development accounts blocks startup. The deployment exposes only the proxy. See [the release procedure](../HANDOFF.md).
   - The official OpenAI Python SDK handles live calls. The application limits the request timeout to 18 seconds, disables SDK retries and permits one retry for invalid generated content. Only approved public fields enter the course context. Pydantic validates recommendation IDs, reasons and uniqueness. RAG links are generated from retrieved rows.
   - A hash of title, description and level plus the model name and vector size determines freshness. Failure to compute a vector leaves the course transaction intact. The next reindex retries missing or stale vectors. Similar courses use only current stored vectors.

## Historical appendix · laboratories 1–9

The following notes describe previous experiments and the initial access gaps. The current permissions table above supersedes the historical matrix.

## Frontend Baseline (Labs 1–2 & 9)

- **File-Based Routing (App Router):** `/`, `/about`, `/courses`, `/courses/[id]`, `/filter`, `/login`, `/account`
- **Server & Client Components:** Server Components by default; Client Components (`'use client'`) for `LikeButton.tsx`, `EnrollForm.tsx`, `ElectiveFilter.tsx`
- **UI & States:** shadcn/ui (`Card`, `Button`), responsive grid (`grid-cols-1 sm:grid-cols-2 lg:grid-cols-3`), `loading.tsx`, `error.tsx`, `not-found.tsx`
- **Session handling:** Server Action sign-in, `proxy.ts` optimistic cookie check, `verifySession()` in `lib/dal.ts` calling `GET /me`

## Access Matrix (Lab 9 Baseline)

From `api/try_access.py` (14 of 14 as expected). `-`: the administrator has no student profile.

| Request | Anonymous | Student | Administrator |
|---------|-----------|---------|---------------|
| `GET /courses` | 200 | 200 | 200 |
| `GET /me` | 401 | 200 | 200 |
| `GET /enrollments` | 401 | 403 | 200 |
| `POST /enrollments`, for yourself | 401 | 201 | - |
| `POST /enrollments`, for another | 401 | 403 | 201 |

### Open Spots to Close (from `scan_routes.py` and `scan_graphql.py`)

| Route or field | Verdict | Planned fix |
|----------------|---------|-------------|
| `GET /` | by design: public status root | keep open |
| `GET /courses` | by design: public catalog | keep open |
| `GET /courses/{id}` | by design: public course details | keep open |
| `POST /courses/{id}/like` | open hole | require `CurrentUser` |
| `POST /students` | open hole | restrict with `AdminUser` |
| `GET /students/{id}` | open hole | require `CurrentUser` + `can_access_student` |
| `GET /students/{id}/enrollments` | open hole | require `CurrentUser` + `can_access_student` |
| `GET /stats/courses` | by design: aggregate counts, no PII | keep open |
| GraphQL `courses`, `course` | by design: public catalog | keep open |
| GraphQL `student` | open hole | `IsAuthenticated` + `can_access_student` |
| GraphQL `enrollments` | open hole | `IsAdmin` |
| GraphQL `Course.enrollments` | open hole | `IsAdmin` |
| GraphQL `Student.enrollments` | open hole | `IsSelfOrAdmin` |
| GraphQL `enroll` | open hole | require auth + `can_access_student` |
| GraphQL `likeCourse` | open hole | `IsAuthenticated` |

## Security Threat Table (Lab 9 Baseline)

| Where | What can break | How it is covered | How it was checked |
|-------|----------------|-------------------|--------------------|
| Login form | User enumeration via error messages or timing; brute-force guessing | Uniform 401 `"Incorrect email or password"` with `WWW-Authenticate: Bearer`; `DUMMY_HASH` verified when e-mail is unknown | `try_auth.py` (6/6), `try_timing.py` (`67.6 ms` vs `68.2 ms` protected vs `5.9 ms` vs `73.7 ms` unprotected) |
| Passwords and key | Plaintext password leak; weak/missing JWT key; leaked `.env` | Argon2id (`PasswordHash.recommended()`, 64 MiB, 3 passes, 4 threads); `Field(min_length=32)` with no default; `.env` in root `.gitignore` | `check_users.py` (4/4), Experiment 1 |
| Token and role | Forged tokens (`alg: none`, wrong key, edited payload, expired, missing `exp`, wrong `iss`); stale admin privileges | Strict `jwt.decode` (`algorithms=["HS256"]`, `issuer="course-catalog-api"`, `require=["exp", "sub", "iss"]`); role fetched from PostgreSQL on every request | `try_tokens.py` (9/9 vs 3/9), Experiment 4 |
| Permissions on objects | BOLA (`studentId` spoofing); forgotten endpoints; GraphQL alternate paths | `require_admin` & `can_access_student` in REST; `IsAuthenticated`, `IsAdmin`, and nullable `IsSelfOrAdmin` on `Student.email` in GraphQL; route scanners | `try_access.py` (14/14), `try_graphql_access.py` (9/9), `scan_routes.py`, `scan_graphql.py` |
| Cookie and Next.js | XSS token theft; CSRF; relying only on proxy check | `httpOnly`, `secure`, `sameSite="lax"`, `path="/"`, `maxAge=900` cookie; `proxy.ts` + `verifySession()` calling `GET /me` | DevTools (`document.cookie === ""`), Experiment 7 |
| Logout and lifetime | Stolen JWT valid until `exp` after cookie deletion | 15-minute `exp` limit; server-side cookie deletion on logout | Experiment 8 |

## Database Notes (Lab 6 Baseline)

### Constraint Violation Log

| # | What we violate | SQLSTATE | Constraint | API response |
|---|-----------------|----------|------------|--------------|
| 1 | NULL in `courses.title` | 23502 | `column "title"` (NOT NULL) | 422 Unprocessable Entity |
| 2 | `courses.credits = 0` | 23514 | `courses_credits_check` | 422 Unprocessable Entity |
| 3 | `courses.likes = -1` | 23514 | `courses_likes_check` | 500 Internal Server Error |
| 4 | One-letter student name | 23514 | `students_name_check` | 422 Unprocessable Entity |
| 5 | Duplicate student email | 23505 | `students_email_key` | 409 Conflict |
| 6 | Duplicate course id | 23505 | `courses_pkey` | 409 Conflict |
| 7 | Repeated enrollment | 23505 | `enrollments_course_id_student_id_key` | 409 Conflict |
| 8 | Nonexistent course enrollment | 23503 | `enrollments_course_id_fkey` | 404 Not Found |
| 9 | Nonexistent student enrollment | 23503 | `enrollments_student_id_fkey` | 404 Not Found (or 422) |
| 10 | Deleting course with enrollments | 23001 | `enrollments_course_id_fkey` | 409 Conflict |
| 11 | Deleting student (cascade) | — | `enrollments_student_id_fkey` (CASCADE) | 204 No Content |

### Index Benchmark (`enrollments.student_id`, `idx_demo`: 500 courses, 20k students, 50k enrollments)

Query: `SELECT * FROM enrollments WHERE student_id = 777;`

| Metric | Before index | After index |
|--------|--------------|-------------|
| Access method | `Seq Scan` | `Bitmap Heap Scan` / `Bitmap Index Scan` |
| Cost | ~1042.00 | ~15.59 |
| Rows Removed by Filter | ~49,997 | 0 |
| Execution Time | ~3.5 ms | ~0.05 ms |

### Normalization, Locking, and Injection Notes (Lab 6 Bonus)

- **Normalization:** Splitting flat registrations into `students`, `courses`, and `enrollments` removes update, delete, and insert anomalies.
- **Lost update & row locks:** Atomic `UPDATE courses SET likes = likes + 1` avoids lost updates by using PostgreSQL row-level locks.
- **SQL injection:** Parameterized queries / ORM treat user input strictly as literal data, never SQL syntax.
- **Transactions:** Creating a student and enrollment inside one transaction rolls back cleanly on FK failure (`read committed` hides uncommitted rows).

## Decisions Recorded So Far

1. **`courses.id` as text slug vs `students.id` as `bigint`:** Human-readable natural IDs for course URLs; surrogate keys for students whose names/emails can change.
2. **`RESTRICT` on `enrollments.course_id`, `CASCADE` on `enrollments.student_id`:** Protects courses with active enrollment history while automatically cleaning up enrollments when a student is deleted.
3. **`timestamptz` and `text`:** Timezone-aware timestamps for global consistency; `text` + `CHECK` avoids arbitrary `varchar(n)` limits in PostgreSQL.
4. **Role read from DB on every request:** One primary-key `SELECT` per authenticated request enables instant privilege revocation when roles change.
5. **Nullable closed GraphQL field (`Student.email`):** Enforcing `IsSelfOrAdmin` on the field protects all query paths without nulling out the entire parent `Student` object.
6. **`verifySession()` in DAL instead of relying on `proxy.ts` alone:** `proxy.ts` only checks cookie presence; `verifySession()` validates the JWT against `GET /me`.

## Experiment Log (Lab 9)

| No. | Experiment | Observation | Cause | Fix |
|-----|------------|-------------|-------|-----|
| 1 | Missing/short key; two password hashes | `ValidationError`; two hashes differ | `min_length=32` with no default; Argon2id uses random salt | Restored 64-hex-char `SECRET_KEY` |
| 2 | Login timing with/without `DUMMY_HASH` | `67.6 ms` vs `68.2 ms` (protected) vs `5.9 ms` vs `73.7 ms` | Skipping hash verification leaks user existence | Kept `DUMMY_HASH` verification in `auth.py` |
| 3 | Forged tokens with signature check off | `9/9` normally vs `3/9` with `verify_signature: False` | Skips HMAC, `exp`, `iss`, and `require` checks | Kept strict verification in `security.py` |
| 4 | Live DB role change with same token | Immediately flips `200`/`403` | `get_optional_user` loads `User` from DB each request | Restored original roles |
| 5 | Owner check removed on `POST /enrollments` | `try_access.py` dropped to `13/14` | Trusted `studentId` from JSON body (BOLA) | Restored `can_access_student` in `main.py` |
| 6 | Field permission vs root permission; non-null | Emails leaked via alternate paths / whole object nulled | Multiple GraphQL paths; error bubbling | Field-level nullable `IsSelfOrAdmin` |
| 7 | Forged cookie; `proxy.ts`-only protection | `307 -> /login` with DAL vs `200` without | `proxy.ts` checks cookie presence only | Kept `verifySession()` in `app/account/page.tsx` |
| 8 | Copied token after logout | Returns `200` on `GET /me` until `exp` | Stateless JWT remains valid until 15-min expiry | Short 15-minute `exp` (no revocation in project scope) |
