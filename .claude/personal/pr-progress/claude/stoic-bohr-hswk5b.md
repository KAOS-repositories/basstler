PR: https://github.com/KAOS-repositories/basstler/pull/414 (closes #410)

## Plan
- Let an abstract method's implementation keep `:param:`/`:return:` fields
- Make scripts/format_docstrings.py run from the workspace environment

## Done
- Rule changed in DocumentationRules, AGENTS.md regenerated
- dev group lists docformatter and tqdm; the script starts its tools via sys.executable; a CI step runs it
- PR opened, unlabelled (patch)

## Next
- Watch CI and review on #414
