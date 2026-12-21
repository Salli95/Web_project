# AI use

| Area | How we used AI | How we checked the work |
|---|---|---|
| Repository | Combined the frontend, API and database projects and configured them to share one `.env` file. | Checked Git status and how each service loads settings. |
| Development | Drafted Docker Compose and CI changes, course search, recommendations and tests. | Ran local builds, migrations, API checks, browser tests, Lighthouse and dependency audits. |
| Documentation | Drafted the release and demo guides, then shortened the project docs in English. | Compared the docs with the specification, routes and seed data. Recalculated mock search scores. |
| Acceptance review | Compared the deployed revision with the specification and proposed fixes for validation, pagination, startup data and embeddings. | Ran the local suite, tested browser flows and checked the deployed search, recommendations and answers. Independently recomputed the four closest neighbors for all 12 stored vectors. |
