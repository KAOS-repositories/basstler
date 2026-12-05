# Your own playbook

A project's `basstler_playbook.py` reaches everyone who works on the project. Components
that are yours alone, such as your focus areas or an opt-in distribution only you use,
go in a personal playbook instead: `.claude/personal/basstler_playbook.py` on your
personal-notes branch. basstler adds its components after the project's playbook
wherever it runs: the `basstler` command, the turn-end hook, plan validation, feature
tips and the setup checklist. `basstler skills build` and the code rules leave it out,
because the files they write reach every contributor.

The module declares its components as a `Playbook` under `BASSTLER_PLAYBOOK`:

```python
from dataclasses import dataclass

from basstler.plan.work_classification import FocusArea
from basstler.playbook.playbook import Playbook
from basstler.recommender.contribution import RecommenderContribution


@dataclass(frozen=True)
class PhdArea(FocusArea):
    """Work toward the thesis."""


BASSTLER_PLAYBOOK = Playbook((PhdArea(), *RecommenderContribution.playbook_components))
```

## Approving it

The notes branch can be shared, and anyone who can push to it could change the module, so
a clone runs it only once you approve that exact version. Session start fetches the
branch; then, in the clone:

```bash
basstler playbook show-personal
```

prints the module's git blob id and its source. Read the source, then:

```bash
basstler playbook approve-personal <blob-id>
```

records the id in the clone's git config (`basstler.approvedPersonalPlaybook`). Any later
change to the module, whoever pushed it, is not run until you approve the new version;
basstler warns when that happens. A clone that approved nothing, such as another
contributor's, never runs the module and says nothing about it.

basstler reads the approved module before any command runs, so one that fails to load,
such as one importing a distribution that is not installed, stops every `basstler`
command and the turn-end hook in that clone. Withdraw the approval to recover:

```bash
git config --unset basstler.approvedPersonalPlaybook
```
