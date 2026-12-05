## Plan
- Name docs/ and its build directory in basstler.locations; review-triage's README derives from it
- `docs` dependency group (sphinx, myst-parser, shibuya, sphinx-design, sphinxcontrib-mermaid, sphinxcontrib-bibtex), uv lock
- docs/conf.py + docs/index.md holding every existing page
- SETUP.md's two out-of-tree links to GitHub (owner's choice)
- CI `docs` job: sphinx-build -W
## Done
- Gathered; owner approved the six dependencies and the link change; draft PR #417
## Next
- Implement, build with -W, code-rules check, review
