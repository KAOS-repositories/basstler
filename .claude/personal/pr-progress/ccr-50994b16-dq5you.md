## Plan
- Policy model, registry read, `basstler recommender show-policy`, opt-in distribution
- Address the owner's review of #388

## Done
- basstler-recommender: PriorityPolicy (_priorities.yaml), show-policy, RecommenderContribution (no entry point)
- Review at 2a936f2a; 2aac64d0: focus areas checked against the checkout's playbook, bucket points must rise
- All 15 review threads resolved except HasName (blocked on a krrood release)
- Owner's _priorities.yaml on the registry's notes (budget 12, limit 3, S/M/L/XL at 50/200/800, phd >= 50%)
- Planned personal-playbook (PhdArea kept off the shared root playbook) and thesis-repository creating the repository

## Next
- Merge main (now with #386, krrood-core) into the branch; import DataclassException from krrood.exceptions
- Owner: add the PyPI pending publisher (project basstler-recommender, workflow publish.yml, environment pypi-basstler-recommender)
