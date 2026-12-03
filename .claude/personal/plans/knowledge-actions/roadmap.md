# knowledge-actions - standing rules

- The research behind this plan: https://claude.ai/artifact/SXJhhpkiSASKcTDcgx6ksU (summary and recommendations) and https://github.com/KAOS-repositories/basstler/tree/claude/personal-notes/.claude/personal/research/design-review (its sources, kept verbatim). Read both before starting an item.
- A terminological knowledge action changes what the code says about classes (TBox): fields, bases, members, generic bindings. An assertive knowledge action (krrood.planning) changes facts about instances (ABox). Both are parameters, a precondition and effects.
- There is one action model: rule fixes, code modifications and recipes are all terminological actions, never parallel mechanisms.
- Wherever a recipe applies, the agent uses it. A hand edit that a recipe would have made is a finding, undone and replayed through the recipe.
- An agent never invents a migration path where a recipe exists. A recurring hand edit is proposed as a new recipe, and the user accepts it.
- A recipe is proven mechanical only when replaying it reproduces the head. A recipe that cannot be (such as replacing a type switch) is checked by the declared invariants instead.
- Every recipe ships with before.py and after.py examples the suite tests.
- krrood's light core is released: basstler imports krrood's concepts (knowledge actions, the class model) from its distributions, never copies them; a copy left until basstler-package/basstler-krrood-dependency lands cites krrood and is listed in NOTICE.
- A recipe can only be applied, proven and found where the code's knowledge is explicit: a precondition is a query, and a query sees only what types, enums, declared relations and owned methods state. Making knowledge explicit is what widens where recipes apply.
