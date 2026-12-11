## Plan
- Answer the 30 review threads of 2026-12-10 (owner) on #408, test-first:
  - git: HasGitCommandRunner mixin; GitCommit type; LocalRepository so a checkout's branch is a Branch; CheckoutChange base for DetachedCheckout/ScratchWorktree (invoking checkout = `git`, worktree runner = `worktree`); switching back raises unless an exception is in flight
  - github: RestPullRequestState is the one REST state (pull_request_state.PullRequestState removed); listings through PullRequestListState.path_from/path_onto (Repository.pull_request_listing_path removed); matching_branch_references_path takes a Branch
  - stack engine: StackedPullRequest is Role[RestPullRequestSummary]; StackedBranch/StackOverview replaced by to_json; BranchRestack holds its StackedPullRequest; RestackResult base declares needs_attention; GitCommit and PurePosixPath in the restack; RemoteBranch.local_reference replaces _tracking_reference; StackRequest holds Remote and a Branch or PullRequestReference
  - rules: a field without its domain type is named for what it holds; never a primitive where a domain type exists or should
- Reply to every thread; leave the association-modelling thread open

## Done
- Stack pass: conflict with main in rest_models.py (imports only) resolved in merge d2282124
- Plan items added: krrood-basstler-codevelopment/association-modelling, basstler-packages/domain-type-sweep (rest of the codebase)

## Next
- Implement, run suites, push with maintenance push, reply to threads, update the description
