# plan-site-ui standing rules

- The public site never writes: a button that changes a plan copies a command or opens GitHub, and editing from the page is BasstlerHub's; never a token in the browser.
- Request text is parsed into a pydantic model at the boundary and never interpolated into a shell or workflow expression.
- Promotability is one rule shared with the stack's promotion order; the site never decides it separately.
- A link that leaves the site (a pull request, branch, issue or GitHub page) opens in a new tab with `target="_blank" rel="noopener"`; links between the site's own pages stay in the same tab.
- What the published build leaves out for a private repository, the locally served site still renders in full: it stays on 127.0.0.1 and is never deployed.
