## Plan
- Sticky `UpstreamReviewsPost` comment and a create-or-edit of one comment per kind (github)
- Mirror run on the runner: fork PR -> upstream PR -> report -> sticky comment
- Session refresh (push refresh ref from the orphan branch, fail fast within 20 s) and read
- Reusable workflow + caller workflow on the orphan branch; installation compares every file
- Maintenance requests refreshes for pushed/restacked and newly contributed branches
- Retire helper session, attach route, request-branch review read; rewrite /upstream-reviews

## Done
- Gathered; owner chose the orphan branch with push-triggered refresh refs, and keeping the request branch for maintenance's open-PR read

## Next
- Tests for the post, sticky comment and mirror run
