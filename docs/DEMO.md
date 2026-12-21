# Seven-minute demo

Use a fresh [local catalog](../README.md) and two browser profiles. Start as a guest in A and sign in as admin in B. Have a new student email and [sample.mp4](../api/seed/sample.mp4) ready.

| Time | Action | Expected result |
|---|---|---|
| 0:00–0:40 | In A, filter by intermediate level, open Modern Frontend and try to enroll. | Four lessons appear, including one preview. Enrollment opens sign-in. |
| 0:40–1:20 | Register, return to the course and enroll. | The new student can start learning immediately. |
| 1:20–2:15 | Play lesson 1, seek to 0:03, mark it complete and open `/my-courses`. | Progress is 25%. Continue opens lesson 2. |
| 2:15–2:55 | Open Modern Frontend in both windows. Wait for both to connect, then like it in A. | The count in B rises without a reload. |
| 2:55–3:55 | In B, open `/admin/courses`, add a lesson to another course and upload the MP4. | Only the admin sees the draft. After upload, A can see the lesson in the course list. |
| 3:55–5:15 | In A, open `/assistant`. Request Python recommendations, try the searches below and ask “Where can I learn FastAPI in Python?” | Recommendations exclude Modern Frontend. The answer links to Backend Foundations. |
| 5:15–6:20 | Save a course, find it in `/favorites` and remove it. Check similar courses. Comment on lesson 1 and delete the comment as admin. | The favorite disappears. Similar courses exclude the current one. The comment disappears after refresh. |
| 6:20–7:00 | Reopen Modern Frontend in B. In A, cancel enrollment and enroll again. | The count changes twice in B. Lesson 1 stays complete. |

## Live search

Use the semantic search field on `/assistant` with an indexed catalog in `AI_MODE=live`. The search on `/courses` matches titles only. These Russian prompts share no words with the English course descriptions. The original English examples are included for comparison.

| Search | Expected course |
|---|---|
| Как развернуть сервис в контейнерах и сохранить данные после перезапуска? | Containers and Production Deployment |
| Как защищать пароли и предотвращать подделку запросов? | Web Security Essentials |
| Как отправлять события открытым вкладкам и восстанавливать оборванное соединение? | Real-Time Apps with WebSockets |
| How can Docker keep data across restarts? | Containers and Production Deployment |
| How do I prevent password leaks or forged browser requests? | Web Security Essentials |
| How can browsers receive instant updates without polling? | Real-Time Apps with WebSockets |

Ask “How do orchids grow during polar nights?” Expect no matching courses and no sources.

## Backup

If the provider is offline, use the local `mock` with `React forms`, `FastAPI Python` and `SQLAlchemy Alembic`. For no results, try `paleobotany oceanography volcanology meteorology`.

If the app is down, show the [catalog](demo/catalog1280.png), [student view](demo/student.png), [lesson](demo/lesson.png), [progress](demo/my.png), [admin panel](demo/admin.png) and [assistant](demo/answer.png).
