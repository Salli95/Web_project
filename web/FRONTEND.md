# Frontend

For the full app, follow the [root README](../README.md). To work on the frontend alone, start the API first. From `web/` run `npm ci` and `npm run dev`. Open [localhost:3000](http://localhost:3000).

## How the pages load

- The catalog stores filters and sorting in the URL. Next.js fetches the selected page and reads `X-Total-Count` for pagination.
- My courses gets the course, enrollment date and progress in one GraphQL query. Screens that need a complete REST list fetch 100 items at a time.
- Next.js reads the `HttpOnly` session cookie on the server. Protected pages redirect signed-out visitors to login and keep the return path in `next`.
- The course page uses a one-time ticket for live updates. If the socket drops, it reconnects and refreshes the counts.
- The player and upload form use `GET` and `PUT` on `/web-api/lessons/{id}/video`. The handler checks the upload origin, streams the file and passes Range requests to the API.

The API uses camelCase fields. Forms display validation messages from the `errors` array in a Problem Details response. See [permissions](../docs/ARCHITECTURE.md#permissions) for the full route list and [deployment settings](../HANDOFF.md#environment) for the public URLs.

## Before a pull request

Run `npm run lint` and `npm run build`. Try the [demo](../docs/DEMO.md) with two browser profiles. Check the catalog, a course and the login page at 360 and 1280 pixels. Test keyboard navigation, visible focus and a Lighthouse accessibility score of at least 90 on each page.
