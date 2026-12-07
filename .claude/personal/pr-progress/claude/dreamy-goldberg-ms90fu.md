## Plan
- Brief reads the item's live state; verdict clean only when all checked and nothing to act on
- Brief held to 3 KB by bounded lists; the plan save warns when the plan takes too much of it
- Second review (2026-12-06): rename SizeLimit/Measure to DocumentSizeLimit/DocumentMeasure; finding limits as CheckedSection fields; one class for the pull request's reference and state; standing rules measured under their brief key so summary_text takes a mapping only
- Warning base in krrood and unifying "sections": answered on their threads, left open for the owner as possible new items

## Done
- First review answered (JSONSerializable base, typed pull request, sections found by subclass)
- Profiled live items: about 5 s and 10 requests after reading only the named pull requests (02f4b997)
- Plan save warns for standing rules over 1,536 bytes and changed item entries over 1,024 bytes
- New item basstler-v3-plans/parallel-brief-reads (posted on #99)
- Restacked on main at aca2af2e (dc315034); merge probe clean
- Second review answered in 3a6dc8a8: five threads fixed and resolved; the warning-base and sections threads answered and left open

## Next
- Owner: confirm the 1,024 / 1,536 / 512 split of the 3 KB brief
- Owner: decide on the krrood warning base and the sections pattern as new items
