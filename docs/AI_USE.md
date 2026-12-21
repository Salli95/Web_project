# How we used AI

We used AI to help combine the lab projects, set up Docker and GitHub Actions, and write parts of the search and recommendation code. Codex helped us review the app, add tests and edit these notes.

We checked the results by starting the app with an empty database, running the test suite and trying the student and admin screens in a browser. We compared live search results with the course list and checked the four closest matches for each of the 12 courses.

One review caught a bug in `createStudent`. GraphQL accepted an invalid email, then REST failed to read the profile. We added a shared email check and a test that creates a student through GraphQL and reads the profile through REST.
