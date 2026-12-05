PR #405 (loop-review-quality/review-session-effort): the kickoff's code review runs at the session's effort.

Plan
- Review effort follows CLAUDE_EFFORT within ReviewEffortBounds (medium to xhigh by default).
- KickoffReviewStep.review_efforts lets a project's playbook change the bounds; a playbook without the step falls back to the default bounds.

Done
- Implemented, tested and pushed at 2683cf9f; review thread on test_kickoff_review.py answered twice.
- Inheriting the default playbook is tracked as basstler-packages/playbook-inheritance.

Next
- Owner resolves the review thread and merges; release unlabelled (patch).
