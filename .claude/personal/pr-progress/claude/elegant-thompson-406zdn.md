## Plan
- Merge main (conflict in github/issue.py imports) - done locally
- Answer the 15 review threads of #407 (2026-12-07):
  - rename WebPage -> HasWebUrl, page_url -> web_url (owner chose it)
  - IssueReference as common base of PullRequestReference; StickyComment holds it
  - mirror refresh/target and exceptions take PullRequestReference / Branch[Repository]
  - timedelta for start allowance and poll interval
  - CheckAnnotation: Path for path, StrEnum for annotation_level
  - reply to the questions (notes duplication, comments vs branch, FailedJobReader)
- Tests first, ruff, pytest; push through maintenance push; update PR description
## Done
- Merged main at 3fb99502
## Next
- Review-thread changes
