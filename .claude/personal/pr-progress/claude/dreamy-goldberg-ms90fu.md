## Plan
- Brief reads the item's live state; verdict clean only when all checked and nothing to act on
- Brief held to 3 KB by bounded lists; tested

## Done
- Review of #406 answered: JSONSerializable base, typed pull request, sections found by subclass (fixed); pydantic limits and exceptions answered
- Profiled 8 live items: 7-18 s before, about 6 s and 12 requests after leaving check states unread (25f226da)

## Next
- Owner: standing rules alone push 2 of 8 briefs past 3 KB; decide whether plan limits change
- Optional speed-ups: read the item's pull requests on their own instead of listing 5 pages; run review-state requests in parallel
