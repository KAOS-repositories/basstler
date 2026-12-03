# Upstream pull request: #346 Eql verbalization

https://github.com/cram2/cognitive_robot_abstract_machine/pull/346

## Checks: success (16/16 passed)


## Reviews

- **tomsch420** — changes requested (2026-06-08T12:00:50Z)
  > The comments i left apply to almost every file. Dont forget that the number 1 enemy is duplicated code. While I have no expertise in this kind of code at some points I could spot duplications already, so I just think that in the code where I have less ideas about there is also duplication. But I like the general system on how you structured the rendering rules/engines.
- **LucaKro** — changes requested (2026-06-08T13:05:43Z)
  > good job, looks cool, but is also super complex, im sure i missed stuff 😅 this PR breaks with a lot of doc and typing conventions we have decided to use, please doublecheck that
- **tomsch420** — changes requested (2026-06-25T10:34:00Z)
  > Overall it looks like a gucci domain model for Natural Language. Just a couple of things:
  > - Install docformatter for yourself and configure pycharm to use it.
  > - Explain words like catamorphism somewhere please.
- **LucaKro** — changes requested (2026-06-25T16:17:32Z)
  > not done yet, but i need to take a break 🥲
- **LucaKro** — changes requested (2026-06-28T23:22:26Z)
  > Good job, the deployed docs makes the review a lot easier!
  > 
  > Find a Robot such that it is assigned to a Mission, and the priority of the Mission is greater than 2
  > => Find a Robot who is assigned to a Mission, and the priority of the Mission is greater than 2
  > 
  > 
  > an Integer that is between 1 and 10 and is not 5
  > an Integer is not greater than 5
  > => This is inconsistent no? either go with "... is ..." or "...that is..."
  > 
  > the first of the tasks of a Worker is completed
  > => the first of a Workers tasks is completed
  > 
  > the Robot to which a Mission is assigned is operational
  > => The robot assigned a mission is operational
  > 
  > a Mission has not been assigned to any Robot
  > => a Mission that has not been assigned to any Robot
  > 
  > a Mission does not exist
  > => a Mission that does not exist
  > 
  > For each department, report the sum of salaries of Employees having the sum greater than 30000
  > => im not sure what this is supposed to mean...departments where the  summed salary of all employees is greater than 30k?
  > 
  > Find a BankTransaction such that the amount of its amount_details is equal to the sum of amounts among BankTransactions whose booking_date is between May 15, 2026 and May 30, 2026
  > => These complex ones get super hard to read and understand, but maybe it is easier with your dynamic highlighting (just looked at your Deep Nesting in Hierarchical Mode, and yea that makes it a lot easier to understand complex sentences
  > 
  > a StaffMember works in a Department
  > => a StaffMember works in a Department
  > 
  > I feel like sometimes commas are missing, which makes sentences hard to read:
  > Find a Pair such that the battery of Robot 1 to which its primary is assigned is greater than 5, the power of Robot 1 is greater than 1, and the battery of Robot 2 to which its secondary is assigned is greater than 3
  > => Find a Pair such that the battery of Robot 1, to which its primary is assigned, is greater than 5, the power of Robot 1 is greater than 1, and the battery of Robot 2, to which its secondary is assigned, is greater than 3.
  > 
  > in the codeblocks, sometimes there are the expected print as a comment inside. remove that, as the block is executed anyways
- **LucaKro** — changes requested (2026-07-01T12:57:50Z)
- **ichumuh** — changes requested (2026-07-03T16:04:54Z)
  > I read part of the verbalization, now its time to go home. in general, the generated text feels a bit awkward sometimes, but idk how avoidable that is without an llm.
- **LucaKro** — approved (2026-07-03T22:24:30Z)
- **ichumuh** — approved (2026-07-05T14:58:59Z)
- 27 more reviews without a body or verdict

## 103 review threads, 8 unresolved

### `krrood/doc/_static/custom.css:4` _(resolved)_

- **tomsch420**: will this be always black then?
- **AbdelrhmanBassiouny**: yes this is for the docs

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372680953>

### `krrood/doc/eql/developer/verbalization.md` _(resolved, outdated)_

- **tomsch420**: is there a warning printed when rules collide?
- **AbdelrhmanBassiouny**: now there's

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372729271>

### `krrood/doc/eql/user/api_mock/autoapi/verbalization_domain/index.html:1` _(resolved, outdated)_

- **tomsch420**: why is this here?
- **AbdelrhmanBassiouny**: removed as the example_domain is now part of source.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372763929>

### `krrood/doc/eql/user/verbalization.md` _(resolved, outdated)_

- **tomsch420**: i disagree that it would be to compare a query verbalization for testing then comparing the queries
- **AbdelrhmanBassiouny**: It could test if it conveys the intended intent; it does not test correct syntax or correct output.
- **AbdelrhmanBassiouny**: so it is not automated testing but human understanding of it testing, it could be a test for the sincerity of the verbalization not of the correctness of the query so I agree with you ont that
- **AbdelrhmanBassiouny**: I gave it more description, if you still think it's misleading, I can remove it

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372772908>

### `krrood/src/krrood/entity_query_language/operators/core_logical_operators.py:144` _(resolved)_

- **tomsch420**: in other frameworks we called this simplify

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372809775>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: claude hyphens grrrrrrr

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372815286>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: weird example

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372816944>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: why do you suddenly include types in the docstrings?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372821842>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/roles.py` _(resolved, outdated)_

- **tomsch420**: inconsistent docstring format >:(

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372831670>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/source_ref.py` _(resolved, outdated)_

- **tomsch420**: no abbrivations

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372837353>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/source_reference.py:7`

- **tomsch420**: i wouldt make this frozen, this really messes up alot of things in python

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372840289>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/formatter.py` _(outdated)_

- **tomsch420**: inherit from https://docs.python.org/3/library/enum.html#enum.StrEnum

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372857506>

### `krrood/src/krrood/entity_query_language/verbalization/rules/chains.py` _(outdated)_

- **tomsch420**: use the standard way of ding this # %%

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372884112>

### `krrood/src/krrood/entity_query_language/operators/aggregators.py:128` _(resolved)_

- **LucaKro**: local imports 👀
- **AbdelrhmanBassiouny**: yeah unfortuantely that has to be there otherwise, it is a cyclic dependency.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372886150>

### `krrood/src/krrood/entity_query_language/operators/aggregators.py` _(resolved, outdated)_

- **LucaKro**: invert and early return

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372899680>

### `krrood/src/krrood/entity_query_language/verbalization/rules/registry.py` _(outdated)_

- **tomsch420**: why is this needed? Why cant i just do classes_of_package or so?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372909263>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/roles.py` _(resolved, outdated)_

- **LucaKro**: how is this comment relevant?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372925791>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/english.py:760`

- **tomsch420**: you can also inherit from (OperatorPhrase, Enum) to use those interchangably

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372930513>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/source_ref.py` _(resolved, outdated)_

- **LucaKro**: typing

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372936794>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/source_ref.py` _(resolved, outdated)_

- **LucaKro**: typing

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372937696>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/formatter.py` _(resolved, outdated)_

- **LucaKro**: hmm idk about this, why just the first like? i feel like this assumes a lot about the docstring structure
- **AbdelrhmanBassiouny**: Because this is just for the hovering, when you hover your mouse on the word, we do not want to show a big chunk of text. If you want to read all of it, click on the hyperlinked word, and you will see the full documentation.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372945152>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/formatter.py` _(resolved, outdated)_

- **LucaKro**: its fine, but i personally prefer the main return (in this case node.target.id) to be in the main branch, and None be the early return

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372950446>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/formatter.py` _(resolved, outdated)_

- **LucaKro**: same as above, but here this actually reduces nesting

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372952427>

### `krrood/src/krrood/entity_query_language/verbalization/pipeline.py` _(resolved, outdated)_

- **tomsch420**: jinja time?
- **AbdelrhmanBassiouny**: done

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372953054>

### `krrood/src/krrood/entity_query_language/verbalization/pipeline.py` _(resolved, outdated)_

- **tomsch420**: use proper code embeddings

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372954890>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/formatter.py` _(resolved, outdated)_

- **LucaKro**: klass 💀 😆

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372959813>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **LucaKro**: i have never heard "Oxford and", only "Oxford Comma"

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372969044>

### `krrood/src/krrood/entity_query_language/verbalization/restriction.py` _(resolved, outdated)_

- **tomsch420**: why?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372970147>

### `krrood/src/krrood/entity_query_language/verbalization/rule_engine.py` _(resolved, outdated)_

- **tomsch420**: looks duplicated

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372980245>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/source_link_resolver.py` _(resolved, outdated)_

- **LucaKro**: please put the docs for the attributes at the attributes, just like everywhere else ^^

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372984822>

### `krrood/src/krrood/entity_query_language/verbalization/verbalizer.py` _(resolved, outdated)_

- **tomsch420**: i dont get why this is needed

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3372987064>

### `krrood/src/krrood/entity_query_language/verbalization/rules/aggregators.py` _(resolved, outdated)_

- **LucaKro**: dont use rtype, we decided against it. Why are there different doc conventions here than what we usually use? 😅 please doublecheck the docs for this PR

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373008662>

### `krrood/src/krrood/entity_query_language/verbalization/rules/aggregators.py` _(resolved, outdated)_

- **LucaKro**: i dont like this, I dont like that its a 1 line wrapper, and i dont get what "applies" means in this context, so i dont think its a good abstraction either

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373014654>

### `krrood/src/krrood/entity_query_language/verbalization/rules/comparator.py` _(resolved, outdated)_

- **LucaKro**: why not make the class a classvar that you can just check against?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373058910>

### `krrood/src/krrood/entity_query_language/verbalization/rules/inference_rule.py` _(resolved, outdated)_

- **LucaKro**: hmm okay sure i see, nvm the other comments regarding this method. Im still not sure about the name tho

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373064759>

### `krrood/src/krrood/entity_query_language/verbalization/rules/inference_rule.py` _(resolved, outdated)_

- **LucaKro**: typing

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373067307>

### `krrood/src/krrood/entity_query_language/verbalization/rules/inference_rule.py:1` _(resolved, outdated)_

- **LucaKro**: i dont like that there are so many functions outside of classes, is there no class you can use for this?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373071983>

### `krrood/src/krrood/entity_query_language/verbalization/rules/logical.py` _(resolved, outdated)_

- **LucaKro**: typing and param doc

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373076512>

### `krrood/src/krrood/entity_query_language/verbalization/rules/logical.py` _(resolved, outdated)_

- **LucaKro**: please also doublecheck the typing in this PR 😅 in my opinion Any should also be explicitly typed

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373082667>

### `krrood/src/krrood/entity_query_language/verbalization/rules/variables.py` _(resolved, outdated)_

- **LucaKro**: hmm cant these rules be added to the actual classes? I think it would be fine for InstantiatedVariable to know how itself is verbalized. Right now if you add another subclass, you also have to know to come here and create a new rule, instead of all of the needed interfaces to be explicitly tied to the original class
- **AbdelrhmanBassiouny**: yeah but I do not want to mix verbalization concerns with the core expressions, it will make it very crowded, and I would say violates SRP.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3373110502>

### `krrood/doc/eql/user/verbalization.md:424` _(resolved)_

- **LucaKro**: no abbreviations, same below in other instances in the file

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3428209024>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **LucaKro**: I had to look up Provenance. any way you can write this for noobs?
- **AbdelrhmanBassiouny**: Sure, I can write a definition for Provenance or use a simpler term.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3428234465>

### `coraplex/src/coraplex/locations/base.py` _(resolved, outdated)_

- **tomsch420**: does this docstring belon here or is it from the abstract interface?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472897532>

### `krrood/doc/eql/developer/verbalization.md:20` _(resolved)_

- **tomsch420**: that is linked to the documentation?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472901103>

### `krrood/doc/eql/developer/verbalization_refactor_plan.md:1` _(resolved, outdated)_

- **tomsch420**: be more careful on what you let claude commit 😭
- **LucaKro**: yea i was thinking the same, but since its in the developer docs maybe it was intended? anyways i dont like this document either 💀
- **AbdelrhmanBassiouny**: That was intentional, because he asked me whether to commit it as it kept updating on it, and I work on multiple PCs, so I intend to remove it in the end before merging anyway.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472917450>

### `krrood/doc/_config.yml` _(resolved, outdated)_

- **tomsch420**: the file still exists. Is this intended?
- **AbdelrhmanBassiouny**: no it should be removed I guess

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472923921>

### `krrood/src/krrood/entity_query_language/core/expression_structure.py:90` _(resolved)_

- **tomsch420**: temporal as word is weird. Also the base class for all date like objects is date, not datetime
- **AbdelrhmanBassiouny**: temporal is not equal to temporary if that's what you mean, temporal means time related.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472931617>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: i like the class name VerbalizationFragment more as Fragment is super generic

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472940645>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: there are real sphinx bib entries you can use

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472943551>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py:502` _(resolved)_

- **tomsch420**: why exactly does the computer have the ability to shout?
- **AbdelrhmanBassiouny**: shouting in text is making it upper case 😅

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472963885>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **tomsch420**: stop 👏 reinventing 👏 the 👏 wheel 👏
- **AbdelrhmanBassiouny**: ok so you mean use the correct way of separating the file into sections using the % operator

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3472990889>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/features.py` _(resolved, outdated)_

- **tomsch420**: number is a very bad name for this enum
- **AbdelrhmanBassiouny**: maybe GrammaticalNumber is better

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473053434>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/aggregation/kinds.py` _(resolved, outdated)_

- **tomsch420**: Shouldnt this belong in the Aggregations types?
- **AbdelrhmanBassiouny**: Moved to vocab

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473074277>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/chain/rules.py` _(resolved, outdated)_

- **tomsch420**: put these comments somewhere they belong, not just randomly in files

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473081763>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/conditions/placement.py` _(resolved, outdated)_

- **tomsch420**: slot bites with pythons slot name. Is there some more dedicated word you can use here?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473101639>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/conditions/predication.py` _(resolved, outdated)_

- **tomsch420**: enum?
- **AbdelrhmanBassiouny**: Removed

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473114740>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/conditions/rules.py` _(resolved, outdated)_

- **tomsch420**: why do you have these name attributes?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473126296>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/framework/phrase_rule.py` _(resolved, outdated)_

- **tomsch420**: why suddenly string types?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473162244>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/framework/planner.py` _(resolved, outdated)_

- **tomsch420**: why not subclasssafe?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473166335>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/framework/specificity.py` _(resolved, outdated)_

- **tomsch420**: this stuff does not look verbalization specific

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473174008>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/match/assembler.py:50` _(resolved)_

- **tomsch420**: ahh here it is. Halal!

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473191511>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/match/planner.py:77` _(resolved)_

- **tomsch420**: Perhaps these things should be called MattchVerbalizationPlan as this is very generic

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473198364>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/query/planner.py` _(resolved, outdated)_

- **tomsch420**: haram name
- **AbdelrhmanBassiouny**: ok no abbreviations, maybe should be called limit_number

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473204565>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/query/planner.py` _(resolved, outdated)_

- **tomsch420**: this looks like a different representation of the API of EQL. Why not unify those?
- **AbdelrhmanBassiouny**: Because in eql it's a boolean argument, and the problem is the direction is an intermediate representation between eql and the verbalization parts that do not see eql expressions anymore and see the analyzed extracted information from them/ the plan.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473206693>

### `krrood/src/krrood/entity_query_language/verbalization/microplanning/coordination.py` _(outdated)_

- **tomsch420**: common superclass time?
- **AbdelrhmanBassiouny**: yeah, I have to think if that's possible here. Since these types are different domains/unrelated maybe that's a smell that the code requires three unrelated types. Maybe a Protocol could be a solution here without having to modify SymbolicExpression.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473230797>

### `krrood/src/krrood/entity_query_language/verbalization/microplanning/coordination.py` _(resolved, outdated)_

- **tomsch420**: type ConjunctList = List[FlodNode]
- **AbdelrhmanBassiouny**: oh didn't I could do that, nice !

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473232761>

### `krrood/src/krrood/entity_query_language/verbalization/microplanning/coordination.py:269` _(resolved)_

- **tomsch420**: also very generic name

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473236448>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/determiner_processor.py:31` _(resolved)_

- **tomsch420**: does this work well with sphinx rendering?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473249458>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/countability.py:19`

- **tomsch420**: looks oddly domain specific. Perhaps use inflect here?
- **AbdelrhmanBassiouny**: Unfortunately, Inflect cannot do that. They are limited anyway.
- **LucaKro**: what do you mean inflect cannot do that? do they return the wrong result?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473271932>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/english.py` _(outdated)_

- **tomsch420**: also here its weird that you define them instead of depending on a library that defines them
- **AbdelrhmanBassiouny**: It's a clozed enumerable set, and the linraries that define them are heavy and to ise them for this is overkill
- **LucaKro**: but i feel like you are missing a few no? Id also rather not hardcode it...

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473289994>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/english.py:913` _(resolved)_

- **tomsch420**: youve used those maps often now. Aggregate them in one place

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473294538>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/words.py` _(resolved, outdated)_

- **tomsch420**: you have an enum containing these exact values already iirc

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473298226>

### `krrood/src/krrood/entity_query_language/verbalization/vocabulary/words.py` _(resolved, outdated)_

- **tomsch420**: use match case, instead of this

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473301252>

### `krrood/src/krrood/entity_query_language/verbalization/context.py` _(resolved, outdated)_

- **tomsch420**: haram
- **AbdelrhmanBassiouny**: ok remove__all__

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473303982>

### `krrood/src/krrood/entity_query_language/verbalization/example_domain.py:1` _(resolved)_

- **tomsch420**: no example domain in the source code
- **AbdelrhmanBassiouny**: I tried many things here, and that was the cleanest solution. The problem is the APIdocs runs for the source and that gets added with them automatically, and thus I can use it in the doc jupyter notebooks to verify and show how it works.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473310938>

### `krrood/src/krrood/entity_query_language/verbalization/navigation_path.py` _(resolved, outdated)_

- **tomsch420**: any
- **AbdelrhmanBassiouny**: Any

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473317765>

### `krrood/src/krrood/entity_query_language/verbalization/value_lexicon.py` _(resolved, outdated)_

- **tomsch420**: haram
- **AbdelrhmanBassiouny**: remove__all__

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473338577>

### `krrood/src/krrood/entity_query_language/factories.py:358` _(resolved)_

- **tomsch420**: why?
- **AbdelrhmanBassiouny**: because when I do `.__name__` I get `an` so I had to make it its own function.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473687426>

### `krrood/src/krrood/entity_query_language/predicate.py` _(resolved, outdated)_

- **tomsch420**: shadows dataclass field which is too generic
- **AbdelrhmanBassiouny**: ok maybe VerbalizationField

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473689136>

### `krrood/src/krrood/entity_query_language/predicate.py` _(resolved, outdated)_

- **tomsch420**: haram type annotations
- **AbdelrhmanBassiouny**: No quotes on type hints.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3473691402>

### `coraplex/src/coraplex/querying/predicates.py:58` _(resolved)_

- **LucaKro**: i like this

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475626487>

### `krrood/src/krrood/entity_query_language/query/aggregation_structure.py` _(resolved, outdated)_

- **LucaKro**: is this necessary information? looks like unnecessary ai comments to me
- **AbdelrhmanBassiouny**: Yeah, I should remove all historical references, or reasoning comments.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475736912>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **LucaKro**: dont get it. also remvoe the strings
- **AbdelrhmanBassiouny**: no quotes for type hints.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475749926>

### `krrood/src/krrood/entity_query_language/verbalization/fragments/base.py` _(resolved, outdated)_

- **LucaKro**: shouldnt this if anything be in the docs of replace? not as strings here?
- **AbdelrhmanBassiouny**: yeah unneeded comment

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475759981>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/aggregation/rules.py` _(resolved, outdated)_

- **LucaKro**: arent those redundant?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475787329>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/conditions/placement.py` _(resolved, outdated)_

- **LucaKro**: python has their own "slots" which mean something completely different. maybe a different name would fit better here?

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3475915435>

### `.github/workflows/krrood-docs-preview.yml:1` _(resolved)_

- **LucaKro**: remove this before merge
- **AbdelrhmanBassiouny**: I think it is fine to stay, now every time I just change the branch name when I am making a PR and it auto deploys.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488599482>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/framework/registry.py:29` _(resolved)_

- **LucaKro**: do we really want to make this mandatory at import?
- **AbdelrhmanBassiouny**: yes because this will register the rules, and if you are importing things most likely you want this to happen, other wise verbalization won't work. And it is not a heavy task, it's only done once.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488658967>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/match/assembler.py:43` _(resolved)_

- **LucaKro**: why? I dont understand why we have this restriction and what the alternative is
- **AbdelrhmanBassiouny**: because more than 3 would be hard to follow you will need to remember the order across two different parts of the sentence. This is a heuristic and I found 3 to be a good limit.
- **LucaKro**: please mention that its just a value you can up with
- **AbdelrhmanBassiouny**: Well, it says that the reader cannot reliably read the values, but I will write it in a simpler more natural language

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488661342>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/query/assembler.py:87` _(resolved)_

- **LucaKro**: delete useless comments
- **AbdelrhmanBassiouny**: this is a sectioning comment it divides your code into sections nicely.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488662360>

### `krrood/src/krrood/entity_query_language/verbalization/grammar/terms/rules.py:48` _(resolved)_

- **LucaKro**: idk i dont like that those are just guessed fieldnames...why do we need this special exception?
- **AbdelrhmanBassiouny**: This is a fallback; the correct way is the `_identifying_attributes_`, and I find that these fallback fields are not bad and better than without them.

A better thing for the _identifying_attributes_ would be the field metadata, but since that is not implemented yet, I would leave that to a different PR that introduces that feature.
- **AbdelrhmanBassiouny**: you know what I changed my mind, I will do a minimal version of it here.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488664947>

### `krrood/src/krrood/entity_query_language/verbalization/microplanning/referring.py` _(resolved, outdated)_

- **LucaKro**: why way to reduce this nesting? this is a bit much imo

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488669256>

### `krrood/src/krrood/entity_query_language/verbalization/rendering/source_documentation.py` _(resolved, outdated)_

- **LucaKro**: unbvert and early continue for less nesting

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488672734>

### `test/krrood_test/dataset/frozen_classes.py:18` _(resolved)_

- **LucaKro**: docs

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3488693353>

### `krrood/src/krrood/patterns/field_metadata.py:1` _(resolved)_

- **LucaKro**: how do you intent that someone extends it? like subclassjsonserializer where they implement as_dict, and in there they call as dict of the superclass and unpack it?
- **AbdelrhmanBassiouny**: Actually, I think this should be through Roles, because extensions are added by adding extra fields. If we use subclassing it won't work because what if I want two fields one existing in a subclass and the other in another subclass. We need a FieldMetadataInstance that is aware of all of its roles, so you can ask about them, and you can combine them, one can have a Gramatical Field, and another a PartWholeRelationship, and another an IdentifiyingField.

I did not do it as a Role because that requires the Role PR and I do not want to mix both now.
- **AbdelrhmanBassiouny**: ok now it's handled through a List of other_metadata at construction.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3506028939>

### `krrood/src/krrood/patterns/field_metadata.py` _(resolved, outdated)_

- **LucaKro**: why the attributes here? i thought just set them when creating the class and then call as_dict()
- **AbdelrhmanBassiouny**: claude hiccup

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3506035016>

### `krrood/doc/eql/user/verbalization.md` _(resolved, outdated)_

- **LucaKro**: please remove those comments inside the codecells. the correct output will be shown below the cell as the cell is executed

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3506064495>

### `krrood/doc/eql/user/verbalization.md:81` _(resolved)_

- **ichumuh**: output is "Find a Robot such that it is assigned to a Mission, and the priority of the Mission is greater than 2".
i think "Find a Robot that is assigned to a mission with priority greater than 2" would be better, or at least "Find a Robot that is assigned to a mission and the mission has a priority greater than 2"
- **AbdelrhmanBassiouny**: Done

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3518689445>

### `krrood/doc/eql/user/verbalization.md:95` _(resolved)_

- **ichumuh**: output "an Integer is between 1 and 10 and is not 5
either an Integer is greater than 10, or the Integer is less than 0
an Integer is not greater than 5"
sounds weird to me, I'd drop the "is"?
- **ichumuh**: also "either ... or" is technically no? so sometimes this verbalization will be wrong
- **AbdelrhmanBassiouny**: Yes you are right, done.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3518706802>

### `krrood/doc/eql/user/verbalization.md:114` _(resolved)_

- **ichumuh**: "the first of the tasks of a Worker is completed
the first of the tasks of a Worker is not completed"
double "of the" is difficult to parse, especially when this becomes more complex.
"the first of the tasks" -> "the first task"?
- **AbdelrhmanBassiouny**: Done

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3520722391>

### `krrood/doc/eql/user/verbalization.md` _(resolved, outdated)_

- **ichumuh**: I no understand many many fancy word
- **AbdelrhmanBassiouny**: Made claude rewrite it in simple plain english and also explain the jargons

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3520776285>

### `krrood/doc/eql/user/verbalization.md` _(resolved, outdated)_

- **ichumuh**: "the Person by which a Book is owned" sounds very unnatural. "the person who owns the book"
- **AbdelrhmanBassiouny**: I was able to do it due to 'by' preposition being agentive and thus indicating the usage of 'who'.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3520874568>

### `krrood/doc/eql/user/verbalization.md:278` _(resolved)_

- **ichumuh**: "Find a Period such that the begin and end of the Period have the same month and year"
beginning
- **AbdelrhmanBassiouny**: I didnit using GrammarMetaData as this is a rename of the field, so I added a display_name option, I am not sure if it's something to be detected naturally which foem to use, but a proper general handling would require another PR that I also have which uses an LLM once offline to fill all metadatas and we review it and only use it again for when we update the code, so it is never used online.

<https://github.com/cram2/cognitive_robot_abstract_machine/pull/346#discussion_r3520904652>

