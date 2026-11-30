### Plan
- Board on the tracking issue, kept current by session hooks (start, turn end, end); optional Actions caller on PR state changes
- Setup offer of the optional caller: private-plans-board-setup

### Done
- e5bc4253 board + in-place comment; fa7782b4 update command + reusable workflow; f1bf6e52 session sync hooks, sync command, PR-only caller
- hub, github, core, plan, review-triage, rules, basstler suites green locally at f1bf6e52; pre-commit passes
- Plan notes of private-plans-issue and private-plans-board-setup updated to the session-driven design

### Next
- /code-review high --fix 349, push its fixes
- CI on f1bf6e52 not read yet
