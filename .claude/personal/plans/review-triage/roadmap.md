# review-triage — standing rules

- A file is mechanical only when equality is proven after the allowed normalisations; anything unparsable or unknown needs review.
- A runtime string literal is never rewritten by a rename.
- Analysis never imports the code it analyses: checkers, fixes and the triage parse source with libcst or ast; class hierarchies and signatures come from static readers such as DefinitionIndex, never from live modules.
- Mark the files a pull request changed since a reviewer's last review as viewed for that reviewer. The Actions run can only mark them for the token's owner, so every other reviewer runs a command on their own computer; design how a team shares this before building it. Raised on #215's README thread.
- About 18 GitHub models outside #215's concepts still redeclare their repository field. Move each onto the RepositoryMember mixin, per the rule that a shared field is declared once; a mechanical cleanup in its own pull request, after #215 merges.
- mark-viewed takes one pull request. This runs it over every open pull request the logged-in account authored, in the repositories given (the fork and basstler by default), and reports per pull request how many files it marked viewed and how many are left to read, so the review backlog is cleared in one command.
