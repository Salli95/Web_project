# Seven-minute demo

Start with a fresh [local setup](../README.md). Open two browser profiles. Leave the first signed out and sign in as admin in the second. Have a new student email and the [sample video](../api/seed/sample.mp4) ready.

| Time | What to do | What to expect |
|---|---|---|
| 0:00–0:40 | Filter by intermediate level. Open Modern Frontend and click Enroll. | The course has four lessons and one preview. The site asks you to sign in. |
| 0:40–1:20 | Register as a student and enroll. | You return to the course and can open the first lesson. |
| 1:20–2:15 | Play the video, skip to 0:03 and mark the lesson complete. Open My courses. | Progress is 25%. Continue opens lesson 2. |
| 2:15–2:55 | Open the same course in both windows. Like it as the student. | The admin sees the count change without refreshing. |
| 2:55–3:55 | As admin, add a lesson to another course and upload the sample MP4. | Only the admin sees the draft. After upload, the student can see the lesson in the list. |
| 3:55–5:15 | As the student, open `/assistant`. Request Python recommendations, try the searches below and ask “Where can I learn FastAPI in Python?” | Recommendations skip enrolled courses. The answer links to Backend Foundations. |
| 5:15–6:20 | Save a course, open Favorites and remove it. Check similar courses. Leave a lesson comment and delete it as admin. | The saved course disappears. Similar courses exclude the current course. Refresh the lesson to see that the comment is gone. |
| 6:20–7:00 | Open Modern Frontend in both windows. Cancel enrollment and enroll again. | The count changes twice. Lesson 1 stays complete. |

## Search examples

Use the search box on `/assistant` with `AI_MODE=live` and an indexed catalog. These queries use different words from the matching titles and descriptions.

| Query | First result |
|---|---|
| SQL | Relational Databases: PostgreSQL |
| How do I prevent password leaks or forged browser requests? | Web Security Essentials |
| How can browsers receive instant updates without polling? | Real-Time Apps with WebSockets |

Ask “How do orchids grow during polar nights?” The assistant should say the catalog has no matching courses and show no sources.

## If the network fails

Use the local `mock` mode. Try `React forms`, `FastAPI Python` and `SQLAlchemy Alembic`. For an empty result, try `paleobotany oceanography volcanology meteorology`.

If the app is down, show the saved screenshots of the [catalog](demo/catalog1280.png), [course](demo/student.png), [lesson](demo/lesson.png), [progress](demo/my.png), [admin page](demo/admin.png) and [assistant](demo/answer.png).
