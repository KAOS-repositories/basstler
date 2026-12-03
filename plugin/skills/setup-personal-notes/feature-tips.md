# `feature_tips` — new features' hints among Claude Code's tips

Every session start writes the hints of the features a release adds to a tips file.
Claude Code shows them among its own spinner tips once the user's settings name that
file.

Only when the `feature_tips` row is `info` and names settings to add: ask once, with
`AskUserQuestion` ("Show them (Recommended)", "Not now"). On "Show them", add the
setting the row names to the user settings file it names: read the file, merge the
setting into any `spinnerTipsOverride` already there, keep every other key, and write
it back. The tips appear from the next session.

An `info` row naming another tips file, or a cloud session, is context: Claude Code
reads one tips file, and a cloud session's user settings start fresh.
