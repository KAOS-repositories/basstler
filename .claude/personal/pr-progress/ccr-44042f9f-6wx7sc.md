## Plan
- Plan items list `sources` as CSL items (id, type, title, URL, optional note), shown on the card, named in the kickoff brief, added by item_bootstrap record/update --sources.

## Done
- Second review answered in ae8c583: HasSourcesToAdd mixin, `web_url`, krrood Mixin copied into basstler.mixin, specific pydantic error assertions; 3 threads resolved.
- All distribution suites green at ae8c583 (PR #386, draft, release:minor).

## Next
- Owner reads the replies (forbid, HttpUrl, pydantic error vs DataclassException) and reviews again; mark ready once reviewed.
- Open: a size limit on sources per item; unify ReferenceSource with GoalLink once #379 lands.
