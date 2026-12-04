## Plan
- Workflow-run fallback for refused check runs, without try-except, on existing run models

## Done
- Fallback with tests (d705bcb9); review fixes: statuses kept, latest run per workflow, `is_forbidden`, paging-refusal test (4ce362aa)
- CI green at 4ce362aa; merges cleanly into main at 4c7b767d (merge-probe)

## Next
- Owner review; open question: a rate-limit 403 reads as a refused permission
