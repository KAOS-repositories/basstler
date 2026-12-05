## Plan
- Wait for CI on #417 (docs job included); mark ready once green
## Done
- docs group (6 tools, owner-approved), uv.lock; docs/conf.py, docs/index.md over every existing page
- SETUP.md's two out-of-tree links to GitHub (owner's choice); DOCUMENTATION(_BUILD) in basstler.locations
- CI `docs` job: sphinx-build -W; local -W build, ruff, code-rules check, core + review-triage tests pass
- Kickoff review: nav titles for the two review-triage pages fixed; DOCUMENTATION_BUILD kept as the notes ask
## Next
- Read CI on the head commit; owner review
