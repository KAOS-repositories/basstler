## Plan
- Policy model, registry read, `basstler recommender show-policy`, opt-in distribution
- Address the owner's review of #388

## Done
- basstler-recommender: PriorityPolicy (_priorities.yaml), show-policy, RecommenderContribution (no entry point)
- Review at 2a936f2a: violations as PolicyViolation exception dataclasses; renamed fields; size-bucket and topic docs, docs/recommender.md
- 12 of 15 threads resolved; 3 answered and left open (bucket enum, CSL/BibTeX, HasName)
- Planned adopt-krrood-has-name (work-recommender) and frozen-subclass-safe-generic (CRAM krrood-patterns); field-metadata-mapping note extended

## Next
- Owner: close the bucket-enum and CSL/BibTeX threads if the answers suffice
- Owner: decide on checking weekly-target focus names and rising bucket points
- Owner: write their _priorities.yaml; add a PyPI pending publisher for basstler-recommender
- After #386 reaches main: import DataclassException from krrood in exceptions.py
