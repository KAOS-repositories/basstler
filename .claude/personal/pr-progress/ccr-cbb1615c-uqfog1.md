## Plan
- ItemKind (bug, maintenance, feature) and Leverage (high, medium, low); focus areas and the new-item kind requirement are playbook components; validated on save.
## Done
- Rename cleanup to maintenance, medium leverage, kind required on new items (configurable), --kind on record/update.
- Plan focus and every item's kind backfilled on the notes branch (223 items).
- Three medium code reviews run and their fixes pushed; CI fixes.
## Next
- Confirm CI green on the latest push.
- Open review findings: record accepts a new item without kind (the save refuses it); plan site validates with the default playbook; leverage not backfilled.
