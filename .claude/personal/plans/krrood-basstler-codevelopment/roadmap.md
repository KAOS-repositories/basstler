# Develop basstler and krrood together

- Dependencies run one way: krrood-core, then basstler, then krrood-development-tools. No basstler distribution ever depends on krrood-development-tools.
- Code a released krrood distribution ships is imported, never copied; a copy stays only while no release ships it in a form basstler can use, and says so.
- Requirements across the two repositories are lower bounds, never pins, so a release of either side installs without a matching release of the other.
- A change spanning both repositories is developed through [tool.uv.sources] overrides to the other's checkout and lands only once the other side's release carries what it needs.
- A fix basstler needs in krrood goes to krrood with a test that fails first, and basstler keeps its copy until a krrood release carries the fix.
- The [tool.uv.sources] override to the other's checkout is never committed: CI has no checkout, and uv.lock is built with plain uv lock.
- From #426 review thread 4854291791: first list every such name (WindowsAccount, Repository, release tag and label prefixes) and read which krrood pattern fits, a str subclass or a role for a name; then give them one base. Risk to check first: a frozen ValidatedJSONModel cannot inherit krrood's SubClassSafeGeneric.
