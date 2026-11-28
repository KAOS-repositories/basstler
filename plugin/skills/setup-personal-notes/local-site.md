# A private repository's plans: the local site

The published plan site leaves a private repository's plans out, so `/setup-personal-notes`
step 8 does not publish one. When the `plan_site` row is `info` because this repository is
private:

1. Skip publication.
2. Offer the local site, which serves every private repository's plans on the user's own
   computer. Offer it only on their own computer with systemd, never in a cloud session.
   Ask with `AskUserQuestion`, with "Install it (Recommended)" first, saying it keeps the
   site running from every login and adds a launcher to their apps.
3. On yes, run the command the row names, then relay where the site is served and the
   launcher's name. On no, give them that command for later.

The clone counts as set up with this row: report that its plans are served on this
computer, and whether the service was installed.
