# A private repository's plans: the local site

The published plan site leaves a private repository's plans out, so `/setup-personal-notes`
step 8 does not publish one. When the `plan_site` row is `info` because this repository is
private:

1. Skip publication.
2. In a cloud session, install nothing: the session's computer is not the user's. Tell
   them the local site serves these plans on their own computer, and that running
   `/setup-personal-notes` in Claude Code there offers to install it. The row says the
   same. Skip step 3.
3. Otherwise, offer the local site, which serves every private repository's plans on the
   user's own computer and needs systemd, or on Windows the Task Scheduler. Ask with
   `AskUserQuestion`, with "Install it (Recommended)" first, saying it keeps the site
   running from every login and adds a launcher to their apps.
   On yes, run the command the row names, then relay where the site is served and the
   launcher's name. On no, give them that command for later.

When another repository on the site is private, the `plan_site` row keeps its own verdict
and adds the same recommendation, naming those repositories. It does so only outside a cloud
session and while no local site is installed for the user: offer it as step 3 says, and
judge this repository's own publication by the row's status.

The clone counts as set up with this row: report where its plans are served, and whether the
service was installed.
