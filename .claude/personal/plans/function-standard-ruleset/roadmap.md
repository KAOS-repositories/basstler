# function-standard-ruleset - standing rules

- The standard is a ruleset a project opts into through its playbook; basstler's own rules, its
  AGENTS.md and its own code-rules check do not change in this plan.
- A shape gets a fix only when every place it matches has one correct rewrite; a rewrite that needs
  a name, a sentence or a judgement of purity is check-only.
- Every fix declares whether behaviour is preserved and has before.py and after.py examples; the
  examples come from tomsch420/cognitive_robot_abstract_machine#76 as flow_review recorded it
  (data/cognitive_robot_abstract_machine-76/after-the-standard.patch).
- A fix never creates a finding of the same ruleset: the fixer checks its result before it rewrites.
- The rule texts are flow_review's goals G-STD-01 to 11 (docs/second-design/goals.json); a change of
  wording is decided there, with the user, not here.
- The shapes and what a person had to supply are in flow_review docs/learnings.md, sections 6b and
  6c; read them before an item.
- flows-as-code/flow-shape-rules and flows-as-code/function-shape-refactor keep what is specific
  to flows and build on this plan's ruleset.
