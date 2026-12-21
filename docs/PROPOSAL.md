# Video course catalog

Students choose a course, watch lessons and track progress. Admins publish lessons by uploading a video.

## Extra features

Three features earn one point each (FX-01).

| Feature and purpose | Pages | Routes and access |
|---|---|---|
| Save a course for later | `/courses`, `/courses/[id]`, `/favorites` | Students only, own list. `GET /favorites`, `PUT /favorites/{id}`, `DELETE /favorites/{id}`. |
| Find similar courses | `/courses/[id]` | Anyone can call `GET /courses/{id}/similar?limit=4`. It compares stored vectors and excludes the current course. |
| Ask a question about a lesson | `/courses/[id]/lessons/[lessonId]` | `GET /lessons/{id}/comments` follows lesson access. Only students with access can `POST` to that route. Authors and admins can `DELETE /comments/{id}`. |

## System and data

```mermaid
flowchart LR
    Browser -->|Pages and video| Web[Next.js]
    Browser -->|Public reads and WebSocket| API[FastAPI]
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

## Weekly plan

| Week | Frontend | Backend | Data and security | DevOps and AI |
|---|---|---|---|---|
| 10 | Sign-in forms | API permissions | Passwords and login limits | Access tests |
| 11 | Catalog and uploads | Course and lesson editing | Migrations and seed data | Docker and CI |
| 12 | Player and live counts | Range, events and progress | Indexes and constraints | End-to-end tests |
| 13 | Assistant and favorites | Assistant routes | Access checks | Recommendations and mock |
| 14 | Comments and similar courses | Error handling | Schema review | Search, answers and docs |
| 15 | UI demo | API demo | Data checks | Deployment |

## Risks

Stream large uploads to avoid request size limits. Keep the catalog available if the AI provider fails and retry indexing later. Back up the database and videos together before deployment.
