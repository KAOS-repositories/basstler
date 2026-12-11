PR #432 (bug): a GitHub read that gets no answer is asked again, like a server error, so one dropped connection no longer fails the plan site build.

Plan:
- Retry unanswered reads on the client's retry policy; writes stay single.

Done:
- Fix and tests in 13fdc2dc; affected tests, ruff and code-rules pass locally; draft PR opened.

Next:
- CI (full suites left to it); review.
