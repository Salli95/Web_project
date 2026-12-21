# Course catalog plan

Guests can browse courses. Students can enroll, watch lessons and see where to continue. Admins add courses and publish lessons by uploading videos.

## Three extra features

We chose one feature for each step of studying a course. Each is worth one point under FX-01.

| Feature | Where and why | Access |
|---|---|---|
| Similar courses | On `/courses/[id]`, compare options before enrolling. | Anyone can use `GET /courses/{id}/similar?limit=4`. The current course is excluded. |
| Favorites | Save a course from the catalog or course page and find it later on `/favorites`. | Students manage their own list with `GET /favorites` and `PUT` or `DELETE /favorites/{id}`. |
| Lesson comments | Ask a question while watching `/courses/[id]/lessons/[lessonId]`. | Anyone with lesson access can read `GET /lessons/{id}/comments`. Students with access can post there. Authors and admins can use `DELETE /comments/{id}`. |

## System and data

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

## Weekly plan

See [team roles](TEAM.md) for the requirement IDs.

| Week | Gisg (frontend) | Leylin (backend) | Jackie_JONAS (data and security) | Salli laptop (DevOps and AI) |
|---|---|---|---|---|
| 10 | Sign-in forms | API permissions | Passwords and login limits | Access tests |
| 11 | Catalog and uploads | Course and lesson editing | Migrations and seed data | Docker and CI |
| 12 | Player and live counts | Range, events and progress | Indexes and constraints | End-to-end tests |
| 13 | Assistant and favorites | Assistant routes | Access checks | Recommendations and mock |
| 14 | Comments and similar courses | Error handling | Schema review | Search, answers and docs |
| 15 | UI demo | API demo | Data checks | Deployment |

## Risks

Large uploads can time out, so we stream them and test the proxy limit. If the AI provider fails, students can still use the catalog. We back up PostgreSQL and the videos together so lesson records match the files we restore.
