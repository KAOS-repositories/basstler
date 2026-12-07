## Plan
- Keep the docs build within the Actions budget; answer review questions on docs/conf.py.

## Done
- Moved the site build from a tests.yml job to its own workflow, docs.yml (path-filtered pull requests), since tests.yml went to 9 jobs per push over the budget's 8 (cd06323e).
- Answered the review question on myst_fence_as_directive: other languages already render highlighted; only mermaid needs a directive. Thread left open for the owner.
- Locally at cd06323e: budget tests, ruff, code-rules check, sphinx -W and every suite pass (44 hub browser tests fail in the container on main too).

## Next
- Read CI's pytest results on cd06323e.
- The owner closes the conf.py thread, or asks for more.
