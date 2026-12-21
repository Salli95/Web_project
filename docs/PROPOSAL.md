# Курсор · план проекта

Студент выбирает курс, смотрит видео и сохраняет прогресс. Администратор публикует урок после загрузки видео. Для четырёх ролей выбраны три функции по одному баллу, которые помогают найти нужный курс и вернуться к нему.

## Дополнительные функции и права

| Функция и цель | Интерфейс | Маршруты и доступ | Проверка отказа |
|---|---|---|---|
| Избранное — отложить решение о записи | Каталог, курс, `/favorites` | Только студент. `GET /favorites`, `PUT` и `DELETE /favorites/{course_id}`. Владельца определяет сессия | Admin получает 403. Список второго студента пуст |
| Похожие курсы — найти альтернативу | `/courses/[id]` | Всем доступен `GET /courses/{course_id}/similar?limit=4`. Сравниваются сохранённые векторы | `limit=0` даёт 422. Исходный курс исключается |
| Комментарии — задать вопрос об уроке | `/courses/[id]/lessons/[lessonId]` | `GET /lessons/{lesson_id}/comments` по правам урока. `POST` доступен студенту с правом просмотра. `DELETE /comments/{comment_id}` доступен автору и администратору | Закрытый урок даёт 403. Шестое сообщение за минуту даёт 429 |

## Архитектура и данные

```mermaid
flowchart LR
  Browser -->|HTTPS| Next[Next.js]
  Next -->|REST и GraphQL| API[FastAPI]
  Browser -->|WSS и одноразовый билет| API
  API --> DB[(PostgreSQL 18)]
  API --> Volume[(videos)]
  API --> Provider[OpenAI либо mock]
```

```mermaid
erDiagram
  STUDENTS ||--o| USERS : account
  STUDENTS ||--o{ ENROLLMENTS : joins
  COURSES ||--o{ ENROLLMENTS : accepts
  COURSES ||--o{ LESSONS : contains
  STUDENTS ||--o{ LESSON_PROGRESS : completes
  LESSONS ||--o{ LESSON_PROGRESS : tracks
  COURSES ||--o| COURSE_EMBEDDINGS : represents
  STUDENTS ||--o{ FAVORITES : saves
  COURSES ||--o{ FAVORITES : saved
  LESSONS ||--o{ LESSON_COMMENTS : contains
  STUDENTS ||--o{ LESSON_COMMENTS : writes
```

## Этапы и риски

| Неделя | Frontend | Backend | Data и Security | DevOps |
|---|---|---|---|---|
| 10 | Сессии и формы | Права REST и GraphQL | Пароли и лимиты | Матрица прав |
| 11 | Каталог и загрузка | CRUD и видео | Миграции и данные | Docker и CI |
| 12 | Плеер и счётчики | Range, события и прогресс | Индексы и ограничения | Сценарии приёмки |
| 13 | Помощник и избранное | Маршруты помощника | Проверка прав | Рекомендации и mock |
| 14 | Комментарии и похожие курсы | Проверка ошибок | Аудит и схема | Поиск, RAG и документация |
| 15 | Показ интерфейса | Показ API | Проверка данных | Выпуск после ревью |

Для больших файлов используем потоковую передачу через отдельный обработчик Next.js. При сбое провайдера сохранённые курсы остаются доступны. Векторы можно пересчитать отдельно. Перед выпуском проверяем сохранность томов и резервные копии. Подробности в [архитектуре](ARCHITECTURE.md).
