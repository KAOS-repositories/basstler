## Plan
- ItemKind and Leverage enums; focus names are FocusArea playbook components; validated on save.
## Done
- Implementation, schema doc, tests, review fixes, plan focus backfill.
- CI fixed: the validator no longer loads the whole playbook (broke under stubbed hub modules); the site build passes the playbook's areas; focus added to the block-styled keys test.
## Next
- Confirm CI is green on 0defa4f7; owner review. Follow-ups: require kind on new items, backfill kind, bug-label default.
