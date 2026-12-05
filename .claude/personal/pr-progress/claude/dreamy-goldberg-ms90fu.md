## Plan
- Brief reads the item's live state; verdict clean only when all checked and nothing to act on
- Brief held to 3 KB by bounded lists; the plan save warns when the plan takes too much of it

## Done
- Review of #406 answered: JSONSerializable base, typed pull request, sections found by subclass (fixed); pydantic limits and exceptions answered
- Profiled live items: 7-18 s at first; about 5 s and 10 requests after reading only the named pull requests (02f4b997)
- Plan save warns for standing rules over 1,536 bytes and changed item entries over 1,024 bytes
- New item basstler-v3-plans/parallel-brief-reads for running the reads at the same time (posted on #99)

## Next
- Owner: confirm the 1,024 / 1,536 / 512 split of the 3 KB brief
- Owner: review and mark #406 ready
