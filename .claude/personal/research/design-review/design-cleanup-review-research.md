# Reviewing design cleanups: flows, class graphs and checks

Research on your three inputs (the cleanup-patterns message, `message1.txt` and the voice message), checked against the literature and against what companies ship, then turned into recommendations for the basstler and BasstlerHub plans. A checklist of every point you raised is at the end.

## 1. Bottom line

- **Your voice-message idea holds, and it is the strongest of the ideas.** Comparing each use case's flow at base and head shows a design cleanup in terms of meaning, not just looks. I found trace differencing used for regressions and runtime review (AppMap, semantics-aware trace analysis). I found nothing that uses *consistency across use cases* as a measure of design quality, so that part is new and should start as an experiment.
- **Flows and the class graph answer different questions, so build both.**
  - The flows show what a cleanup *means*: how each query is now realised, and whether all queries follow the same path.
  - The class graph shows what the cleanup *changed in the model*: relations, abstractions and duplication. That covers design moves no trace can see, such as interfaces, mixins and derived generics.
- **Generic quality metrics are weak evidence on their own.** Studies find refactorings rarely remove smells: about 7% of operations (Bavota et al. 2015) and 9.7% of refactorings (Cedrim et al. 2017). Structural metrics often miss improvements developers report (Pantiuchina et al. 2018, AlOmar et al. 2019).
  - So validate every metric against your own labelled corpus before showing it to reviewers, and never use one as a merge gate.
- **The two PRs are an unusually good corpus.** Both are "refactoring-inducing" pull requests in Coelho et al.'s sense, both label their design moves in commit messages, and the verbalization PR already has a behaviour safety net.
  - The verbalization PR began with a Phase 0 safety net: characterization (golden) tests and ratchet guardrails, in commit `e721ee5f5`.
  - Its golden queries are the flows your voice message describes, ready to trace at every phase.
- **Detect → comment → agent fix → resolve is proven practice at Google and Meta**, but only with discipline. Each finding needs a "not useful" control and the detector is disabled above about 10% (Google's Tricorder). Fixes should be named recipes, not free-form edits (Fixit 2, OpenRewrite).

## 2. Each idea against the evidence

### 2.1 Design cleanups seen through flows (voice message)

**Your idea:** for each query, its realisation is a flow through the classes and functions; compare base and head per query. The cleaned-up flow should read as more understandable, more meaningful and more consistent across queries.

**What exists:**
- **AppMap Runtime Code Review** compares traces before and after a change and posts a sequence-diagram "diff" on the PR. It targets performance, security and stability, not design.
- **Semantics-aware trace analysis** (Ramanathan et al., PLDI 2009, the RPrism line) builds semantic views over traces and differences them across versions, to locate regressions.
- **Trace compression** (Hamou-Lhadj and Lethbridge, 2003) groups repeated subtrees into "comprehension units" and scores a trace by a compression ratio. "Utility" methods can be removed safely when the goal is to understand the design; that removed about 40% of objects in their case study.
- **The dynamic-analysis survey** (Cornelissen et al., TSE 2009) covers 176 studies on understanding programs from traces.
- **Process mining** offers vocabulary for "consistent across queries":
  - *Variant analysis* compares groups of executions.
  - *Conformance checking* (fitness, precision) measures how well executions follow one model.

**Gap:** no source I found measures design quality by how *uniformly* different use cases travel through the code. That is your idea, and it is new.

**Recommendation:** trace every golden query of the verbalization PR at each phase commit, abstract the traces, and measure these deterministically:

| Measure | What it says | How |
|---|---|---|
| **Phase conformance** | Every query passes through the same phases in the same order (planning → microplanning → realisation). | Map each traced call to its module or phase; count the queries whose phase sequence fits the declared pipeline. |
| **Structural consistency** | Similar queries take similar paths; queries differ in their path only where they differ in content. | Compare the tree edit distance between two queries' abstracted call trees with the distance between the queries themselves. A high correlation means a consistent design. |
| **Variant count** | How many distinct path skeletons exist, against how many distinct query features exist. | Process-mining variants over the abstracted traces. |
| **Dispatch visibility** | A decision shows as a call to a named rule class, not as a branch hidden inside one function. | Count the calls that dispatch to a rule or subclass method, against the branches inside type-switching functions. |
| **Comprehension units** | How compact the realisation is once repetition is folded. | Hamou-Lhadj's compression ratio, with utility methods hidden and the count of hidden calls always shown. |

- **Caveats:**
  - A trace that gets *longer* is not worse: more small classes give longer traces. The measures above are about uniformity and phase fit, not size.
  - Behaviour must be pinned for the comparison to mean anything. The golden tests pin it: the same sentence at base and head means only the structure changed.
- **Fit with the plans:**
  - This is `flows-as-code/flow-diff` plus `flow-tracer`, applied to *every* example rather than one.
  - It also tests the alternative that `flows-as-code/verdict` keeps open: tagging existing tests as flows.

**Spatial PR note:** flows exposed a cost there too. Routing through the generic interface made `T @ point` five times slower (120 µs against 23 µs) until the change multiplied the stored column directly. A benchmark flow caught a design change's side effect; that is change-evidence's "faster or slower" claim working on a refactor.

### 2.2 Class-diagram change and graph-neighbour concepts (`message1.txt`)

**Your idea:** look at how the class diagram changes (edges added and removed, nearby classes and concepts).

**What exists:**
- **UMLDiff** (Xing and Stroulia, ASE 2005) compares the class models of two versions and records structural "change facts".
- They then detected refactorings by *querying* those facts ("Refactoring detection based on UMLDiff change-facts queries", WCRE 2006). RefactoringMiner later built on a UMLDiff-like algorithm.
- **Python refactoring detection exists, but it is weak:**
  - Py-RefactoringMiner translates Python to Java, which loses Python semantics; only 19 refactoring kinds were validated by hand.
  - PyRef detects 11 kinds natively, at 89.6% precision and 76.1% recall.
  - ActRef (2025) takes an action-based approach.

**Recommendation:**
- Store the class-relation diff from `review-model/class-relations` as UMLDiff-style change facts in the review document.
- Name design moves by query over those facts, as UMLDiff did: "pull up field", "extract superclass", "introduce mixin", "replace inheritance with composition", "move method", "introduce generic parameter".
  - Writing these queries in EQL is natural dogfooding, provided they run in the reviewed repository's CI, since krrood is imported.
  - Each named move is at the *detected* tier, never *proven* (the review-model rule).
- For "graph-wise near classes and concepts", compare two graphs:
  - **Structural graph:** inheritance and associations, taken from the shared definition catalogue.
  - **Conceptual graph:** how similar class identifiers and docstrings are, by TF-IDF or LSI, which is deterministic. This follows C3, conceptual cohesion (Marcus, Poshyvanyk and Ferenc, TSE 2008). C3 used identifier text and improved fault prediction over structural metrics alone.
  - **Finding:** pairs that are close conceptually but far apart structurally are *conceptually related classes that are not related in the model*.
  - Embeddings from a language model may only be a labelled opinion, never a finding.

### 2.3 Knowledge accessibility: queryability and type inference

**Your idea:** measure whether a change made knowledge more accessible: EQL queryability, how easily type checkers infer types, how much krrood can infer, and how coherently the classes connect.

**What exists:**
- **Fowler's "knowledge level"** (*Analysis Patterns*, 1996) splits a model into an operational level and a knowledge level. Your term already has a precise meaning there; it is worth citing.
- **Code models as queryable data:** Moose/FAMIX (a language-independent model whose entities are queried and navigated as objects), CodeQL, Meta's Glean and Google's Kythe. The industry treats code knowledge as "a model you can query".
- **Type completeness:** `pyright --verifytypes` reports the share of a library's public symbols that are fully typed (NumPy went from 18% to over 80% after a one-line fix). It does not check that the types are *correct*. mypy's imprecision and Any reports measure the same from the inside.
- **QMOOD** (Bansiya and Davis, TSE 2002) maps design properties to understandability, extendibility, flexibility and reusability. It is close to your "knowledge level" but generic, and see the caveat in §1.

**Recommendation:** two kinds of queryability, keep them apart.

1. **Domain queryability** (can EQL navigate the model?):
   - The share of fields typed as a project class, which become navigable associations, rather than `str`, `dict`, `Any` or primitives.
   - How many concepts can be reached from each root class.
   - How many fields hold collections without an element type.
   - Read statically from the catalogue. A runtime cross-check with krrood's `ClassDiagram` or real EQL queries is allowed only as a *measured* signal in CI, as flow tracing is.
2. **Type-inference ease** (how much the checker knows):
   - The share of call sites and attribute reads whose receiver type basstler's receiver inference resolves. `experiments/receiver-inference-experiment` already compares it with mypy, Pyright and Pyrefly.
   - `Any` and untyped fields, and `isinstance` checks on project types.
   - Pyright type completeness for public APIs.

**Coherence** comes in through the class-graph measures in §2.4 and §2.6.

### 2.4 Duplication: exact, functional and conceptual

**Your idea:** remove copy-pasted, functionally duplicated and conceptually duplicated code, classes that should relate but don't, duplicated fields, and types that are not the most specific.

**What exists:**
- **Clone types** (Roy, Cordy and Koschke 2009):
  - Types 1–2: identical or renamed copies.
  - Type 3: near copies.
  - Type 4: the same computation written differently. I found no reliable type-4 detector for Python.
- **Missing common superclass:** Snelting and Tip's concept analysis (FSE 1998, TOPLAS 2000) builds a lattice from which members each class and its users touch. It factors common members into new superclasses and guarantees the new hierarchy behaves the same. This is the deterministic method for "these classes share fields or methods but no base".
- **Design-smell catalogue:** Suryanarayana, Samarthyam and Sharma (2014) list 25 smells under abstraction, encapsulation, modularization and hierarchy, including Duplicate Abstraction and Multifaceted Abstraction.
  - Their hierarchy smells name your type-switch case; I could not confirm the exact name "Missing Hierarchy" online.
  - **DPy** (MSR 2025) detects eight of these design smells in Python.

**Recommendation:**

| Duplication | Detection | Strength |
|---|---|---|
| Exact copies (types 1–2) | Same normalised body hash in the shared catalogue | Proven |
| Near copies (type 3) | Token similarity (Pylint's duplicate-code check or jscpd) | Detected |
| Functional (type 4) | Same outputs on the flow examples' inputs | Opinion only |
| Duplicated fields, missing base | Concept lattice over (class × field name and type, method signature); a concept shared by two or more classes with no common ancestor | Detected; becomes a mixin or base |
| Conceptually related, not linked | Conceptual graph against structural graph (§2.2) | Detected |
| Type not the most specific | A parameter typed as a concrete class but using only members of its abstract base → widen to the base (dependency inversion). A parameter typed as a base but checked with `isinstance` for a subclass → narrow it. | Detected |

### 2.5 Relation decisions: association, composition, inheritance, common interface, return type, factory method

**Your idea:** decide between association, composition, inheritance, a common interface, a method's return-type relation and a factory-method relation.

**What exists:** this is a judgement no tool decides. The usable evidence is how members are used:
- A subclass that uses none of what it inherits (*refused bequest*).
- Inheritance used only to share fields, which is better as a mixin.
- Whether any caller uses the subclass through its base type, which is Liskov substitution in practice.
- Snelting and Tip's lattice provides exactly this member-usage evidence.

**Recommendation:** present a **decision prompt**, never a verdict: the relation, its usage evidence, and the krrood or AGENTS.md pattern that applies. Examples:
- "A thing that always belongs to another holds its owner as a required field."
- "Inheritance only for fields → `Has<Field>` mixin."

The agent proposes; the reviewer decides.

### 2.6 Your catalogue of cleanup patterns

Mapped to what can be detected or fixed, with the closest known practice:

| Pattern | Known as | Deterministic signal | Tier |
|---|---|---|---|
| Extract a common interface | Extract Superclass/Interface (Fowler) | Concept lattice over shared signatures | Detected, agent fixes |
| Dependency inversion | Depend on abstractions | Concrete parameter type using only base members (§2.4); Martin's abstractness and instability per package | Detected |
| `isinstance` trees → one class per case | Replace Conditional with Polymorphism; JDeodorant's "type-checking" smell (Tsantalis et al., CSMR 2008), which it detects *and* removes in Java | if/elif chains of three or more branches over project types or a type field | Detected, agent fixes |
| Generics instead of `ClassVar` type tags | Bound generic parameter | `ClassVar[type]` read in methods; `__orig_bases__` access | Fixable |
| krrood pattern classes (JSON serializer, Role, `SubClassSafeGeneric`) | Library adoption | Hand-written `to_json`/`from_json`; a `Generic` without `SubClassSafeGeneric`; delegation that reimplements Role | Fixable or detected |
| Free functions → methods | Move Method; feature envy (JDeodorant) | A module-level function whose first parameter is a project class it mostly reads | Fixable (`code-rule-fixes/method-move`) |
| Constants → enums and `classproperty` | Replace magic literal | Module-level constants, repeated string literals | Fixable |
| Dataclasses over plain classes | — | A class with `__init__` that only assigns fields | Fixable |
| `SpecificityRule` families | Most-specific dispatch, as in multiple dispatch or CLOS method ordering | A rule family with a `priority: int` field; the PR's own commit "Rank SpecificityRule families by class specificity, not a priority int" | Detected |
| Semantic processing phases | Nanopass compilers (many single-task passes with defined intermediate languages; Sarkar, Waddell and Dybvig 2004/05; Keep and Dybvig 2013); NLG's planning → microplanning → realisation pipeline (Reiter and Dale) | Layered import contract per phase (basstler's `package_map` layers) plus phase conformance of the traces (§2.1) | Measured |
| Derived generic parameters | Associated types or type members (Rust, Scala) | A class binding a parameter another bound parameter already fixes | Fixable |
| Fewer base classes to inherit | Collapse Hierarchy | Base count per class; bases contributing no used member | Detected |
| Mixins against duplicated fields and methods | Pull Up Field; traits | A field redeclared in two or more classes | Fixable (`code-rule-fixes/field-to-mixin`) |

### 2.7 Detection → automated comment → agent fixes → resolved

**Your idea:** deterministic detectors post comments, agents fix and resolve them.

**What companies do:**
- **Google Tricorder** shows analysis results in review with a "Not useful" button. Its target is an *effective* false-positive rate under 10%: a finding nobody acts on counts as false, and a detector above the target is turned off until it improves. Often the fix is the *wording* of the finding.
- **Google AutoCommenter** (AIware 2024) uses a language model for best practices that linters cannot check, used by tens of thousands of developers daily. It needs a way to retire outdated rules quickly.
- **Meta's Fixit 2** on LibCST is lint plus autofix, and can run a sweeping codemod while leaving the rule in place for future code. Instagram and SeatGeek use LibCST codemods at scale.
- **OpenRewrite / Moderne** run deterministic recipes over a type-aware tree. Python support is new, and running non-Java recipes requires a Moderne licence. Moderne positions recipes as tools agents call, so agents "no longer need to invent" a migration.

**Recommendation:**
- Every design finding is a templated post (`GitHubPost`) with the fix recipe it suggests, a not-useful control, and a published effective-false-positive rate per detector.
  - The not-useful control is already in the hub plan's evidence-badges item.
- The agent fixes through **named recipes**: move method, pull up field, extract superclass, introduce mixin, replace conditional with polymorphism.
  - A recipe whose result is proven mechanical (code-rule fixes, replayed action plans) needs no reading.
  - One that is not proven, such as replacing a conditional with polymorphism, needs the golden and flow tests unchanged at base and head (change-evidence's "unchanged" claim).
- A language model may *suggest* a design move or word a finding. It never decides a finding (the review-model rule), matching AutoCommenter's role as advice.

### 2.8 Automatic fixers

Covered in §2.6 (Fixable column) and §2.7. The basstler mechanism already exists: `FixableChecker` plus `CodeFix`, with before/after examples. The new fixers belong in `code-rule-fixes`' refactorings track, beside `field-to-mixin` and `method-move`. Moderne's model, where agents call recipes, is the industry precedent.

### 2.9 How reviewers handle refactoring

- **Showing refactorings separately reduces reading.** RAID (Brito and Valente 2021) marks refactorings inside GitHub diffs. Over three months with eight developers, the median lines to review fell from 14.5 to 2 for moves and from 113 to 55 for extractions. JetBrains' RefactorInsight folds refactorings in IDE diffs.
- **Refactoring is often caused by review.** 30.2% of 1,845 Apache PRs were refactoring-inducing, review caused it in 58.3% of those, and they take longer to merge (Coelho et al., ESEM 2021). Both of your PRs are of this kind.
- **Tangled changes hurt.** Refactoring mixed with behaviour changes in one commit complicates review and analysis (Herzig and Zeller, MSR 2013).
  - Your phase-per-commit history is the remedy; the review should keep it visible per commit.
- **Developers see refactoring as costly and risky** (Kim, Zimmermann and Nagappan, FSE 2012 / TSE 2014). Yet Windows 7 modules refactored by a dedicated team lost inter-module dependencies and post-release defects. Evidence that behaviour is unchanged addresses exactly that risk.
- **Commit messages are usable labels.** Self-affirmed refactoring messages name quality attributes and smells, and can be classified automatically at up to 90% (AlOmar, Mkaouer and Ouni 2019/2020). Your commits are labelled this way.
- **Code health has measured business impact, from a vendor.** CodeScene's Code Health (about 25 factors) found 15× more defects and 124% longer issue resolution in red code across 39 codebases (Tornhill and Borg 2022). This is a vendor study on proprietary data, so it is useful as motivation, not as a threshold.

## 3. The experiment on your two PRs

| | Verbalization (cram2#346, 435 commits, merged as `aa650c209`) | Spatial interfaces (fork#527 / cram2#1019, 132 commits) |
|---|---|---|
| Flows | Golden queries and doctests: `test_characterization_coverage.py`, `test_verbalization.py`, the doctests across the package | The benchmark operations (`experiments.spatial_math_experiments.benchmark`), the README's "Adding a space" walkthrough, the tests of each value type |
| Pinned behaviour | Same sentence at both commits | Same expression graphs ("node for node", as the PR states) |
| Design labels | "Phase 1–8" and "Review:" commits | The answers to review threads in the PR description; commits such as "Split IdentifiedObject into the HasID and HasName mixins" |
| What to measure | Flow measures (§2.1) per phase commit; class-graph change facts; detectors before and after | Class-graph change facts, queryability and type-inference measures, derived-generic and mixin detectors, benchmark flows |

**Steps:**
1. **Label each commit** with a design-move enum, from its message and, where possible, the review thread behind it.
   - cram2 is not attached to this session, so its threads need `add_repo` first.
2. **Compute** every measure and detector at each commit's parent and at the commit.
3. **Decide which ones stay**, by three tests:
   - Does each detector fire before its labelled commit and stop after it (recall)?
   - Does it stay quiet on commits that are not design commits (false positives)?
   - Do the measures move in the direction the reviewers wanted?
4. **Only the measures and detectors that pass reach reviewers.** This guards against the metric-validity problems in §1.

## 4. Changes to the plans

- **New basstler plan `design-review`:**
  - Wave 1: corpus and labels, measures, detectors, then the owner's verdict.
  - Wave 2: detectors as `CodeRuleChecker`s posting findings that agents resolve through recipes.
  - Wave 3: design moves and measure deltas in the review document as *detected* and *derived* claims.
- **`flows-as-code`:**
  - Add the cross-flow consistency measures (§2.1) after `flow-diff`.
  - Use the verbalization golden queries as a second experiment beside business_consulting, since it already has a behaviour-pinned refactor history.
- **`review-model/class-relations`:** store relation diffs as change facts, so design moves can be queried from them.
- **`code-rule-fixes`:** add extract-superclass, constant-to-enum, plain-class-to-dataclass and redundant-generic-binding fixes beside `field-to-mixin` and `method-move`.
- **`change-evidence`:** add a characterization marker, so golden tests back the "unchanged" claim a refactor needs.
- **BasstlerHub `semantic-review`:**
  - A per-use-case flow comparison view: base and head side by side, consistency across use cases.
  - A design-delta panel beside the scoped class diagram.

## 5. Risks

- **Goodhart.** Pointless interfaces raise edge counts, and splitting classes lowers per-class complexity.
  - Show measures beside the diagram and flows, never as gates.
  - Validate them on the corpus first.
- **False positives kill adoption.** Hold each detector to Tricorder's under-10% not-useful rate, and retire it otherwise.
- **Python refactoring detection is immature** (translation-based or 11 kinds). Prefer basstler's own proofs and catalogue matching; use PyRef only as a cross-check.
- **Runtime-only signals** (EQL queries, krrood inference, traces) must run in the reviewed repository's CI and be labelled *measured*, because basstler's analysis never imports code.
- **Licensing.** Moderne's non-Java recipe execution is licensed; krrood (LGPL) code copied into basstler needs its NOTICE kept current.

## 6. Checklist of your points

| # | Your point | Covered in | Recommendation |
|---|---|---|---|
| 1 | Cleanups don't obviously show in flows; can they? | §2.1 | Yes: per-use-case flow comparison plus cross-flow consistency measures |
| 2 | Per-query realisation as a flow, compared base vs head (voice) | §2.1, §3 | Trace every golden query at each phase commit |
| 3 | Cleaned flow more understandable, meaningful, consistent across queries (voice) | §2.1 | Phase conformance, structural consistency, variant count, dispatch visibility, comprehension units |
| 4 | Test on your previous PRs (EQL verbalization; cram2#1019 / fork#527) | §3 | Labelled corpus, per-commit measurement, keep only what passes |
| 5 | Extract common interface | §2.6 | Concept lattice; agent recipe |
| 6 | Dependency inversion | §2.4, §2.6 | Concrete-parameter detector; Martin's metrics |
| 7 | Open/closed: `isinstance` trees → classes | §2.6 | JDeodorant-style type-checking detector |
| 8 | Generic usage patterns | §2.6 | `ClassVar` tag fix; `SubClassSafeGeneric` check |
| 9 | krrood pattern classes (JSON serializer, Role, `SubClassSafeGeneric`) | §2.6 | Adoption detectors and fixes |
| 10 | Free functions → classes | §2.6 | `method-move` |
| 11 | Constants → enums and `classproperty` | §2.6 | Fixer |
| 12 | Dataclasses over plain classes | §2.6 | Fixer |
| 13 | `SpecificityRule` pattern | §2.6 | Priority-int detector |
| 14 | Semantic processing phases (verbalization) | §2.1, §2.6 | Layer contract plus phase conformance |
| 15 | Derived generic parameters | §2.6 | Redundant-binding fixer |
| 16 | Fewer classes to inherit from | §2.6 | Base-count and unused-base detector |
| 17 | Mixins against duplicated fields and methods | §2.4, §2.6 | `field-to-mixin`; concept lattice |
| 18 | Exact duplication | §2.4 | Body hash: proven |
| 19 | Functional duplication | §2.4 | Opinion only (no reliable type-4 detector) |
| 20 | Conceptual duplication / related classes not related | §2.2, §2.4 | Conceptual graph against structural graph |
| 21 | Duplicated fields | §2.4 | Concept lattice → mixin |
| 22 | Most specific, accurate types | §2.4 | Widen and narrow detectors |
| 23 | Association, composition, inheritance, interface, return-type, factory relations | §2.5 | Decision prompts with usage evidence |
| 24 | Deterministic detection → comment → agent fix → resolve | §2.7 | Templated posts, recipes, not-useful rate |
| 25 | Code fixers apply changes automatically | §2.8 | `FixableChecker` recipes in `code-rule-fixes` |
| 26 | Knowledge-level changes not in flows | §1, §2.2 | Class-graph change facts |
| 27 | Class-diagram edges added and removed, graph-neighbour concepts | §2.2 | UMLDiff-style facts; design moves as queries |
| 28 | Knowledge accessibility up or down | §2.3 | Domain queryability plus type-inference ease |
| 29 | Queryability via EQL | §2.3 | Static measure; EQL cross-check in CI |
| 30 | Type checkers and krrood inferring types more easily | §2.3 | Receiver resolution, type completeness, Any and `isinstance` counts |
| 31 | Classes more coherently interconnected | §2.2, §2.4 | Concept lattice, conceptual against structural graph, C3-style cohesion |
| 32 | Plans in basstler and BasstlerHub | §4 | One new plan plus additions to five existing ones |
| 33 | Research against literature and companies' tools | §2 | Sources below |

## Sources

- AppMap Runtime Code Review: [The New Stack](https://thenewstack.io/appmap-releases-runtime-code-review-as-a-github-action/), [DEV](https://dev.to/appmap/announcing-appmap-for-github-runtime-code-reviews-for-every-pull-request-47km), [SiliconANGLE](https://siliconangle.com/?p=636309)
- Ramanathan et al., Semantics-Aware Trace Analysis, PLDI 2009: [PDF](https://www.cs.purdue.edu/homes/suresh/papers/pldi09.pdf); RPrism in regression localisation: [arXiv 1505.01286](https://arxiv.org/pdf/1505.01286)
- Hamou-Lhadj and Lethbridge, trace complexity reduction: [VISSOFT 2003](https://webhome.cs.uvic.ca/~mstorey/vissoft2003/submissions/HamouLhadjReducingComplexity.pdf), [thesis](https://www.eecs.uottawa.ca/~tcl/gradtheses/ahamou/AbdelwahabHamouLhadjPhDThesis.pdf)
- Cornelissen et al., program comprehension through dynamic analysis, TSE 2009: [TU Delft](https://repository.tudelft.nl/record/uuid:2ed676bb-99b5-4ce4-afea-c9ed977e89d6)
- Process variant analysis survey: [arXiv 1911.07582](https://arxiv.org/pdf/1911.07582); conformance checking review: [arXiv 2007.10903](https://arxiv.org/pdf/2007.10903)
- Xing and Stroulia, UMLDiff: [ASE 2005](https://www.ase-conferences.org/olbib/p54-xing-241.pdf), [thesis](https://era.library.ualberta.ca/items/73e4bf8c-7c66-4fbd-b35a-340453250a90/download/d92ea325-2801-49a9-8e72-45affc679412)
- Python refactoring detection: [Py-RefactoringMiner](https://github.com/maldil/RefactoringMiner), [PyRef](https://www.inf.usi.ch/lanza/Downloads/Atwi2021b.pdf), [ActRef](https://arxiv.org/abs/2505.06553), [RefactoringMiner](https://github.com/tsantalis/RefactoringMiner)
- RAID: [arXiv 2103.11453](https://arxiv.org/abs/2103.11453); RefactorInsight: [arXiv 2108.11202](https://arxiv.org/pdf/2108.11202)
- Coelho et al., refactoring-inducing PRs, ESEM 2021: [arXiv 2108.10994](https://www.arxiv.org/pdf/2108.10994)
- Herzig and Zeller, tangled changes, MSR 2013: [dblp](https://dblp.dagstuhl.de/rec/conf/msr/HerzigZ13.html)
- Kim, Zimmermann and Nagappan, refactoring at Microsoft: [FSE 2012](https://www.microsoft.com/en-us/research/?p=163533), [TSE 2014](https://www.microsoft.com/en-us/research/?p=167039)
- Refactoring and smells: [Cedrim et al. 2017](https://www.researchgate.net/profile/Diego-Cedrim/publication/318872008_Understanding_the_impact_of_refactoring_on_smells_a_longitudinal_study_of_23_software_projects/links/599476590f7e9b98953af4da/Understanding-the-impact-of-refactoring-on-smells-a-longitudinal-study-of-23-software-projects.pdf), [Pantiuchina et al. 2018](https://www.inf.usi.ch/faculty/lanza/PUBS/P/Pant2018a.pdf), [AlOmar et al., design metrics vs perception](https://arxiv.org/pdf/1907.04797), [Bavota et al. via citing paper](https://www.iris.unisa.it/bitstream/11386/4708436/2/J9.pdf)
- Self-affirmed refactoring classification: [arXiv 2009.09279](https://arxiv.org/abs/2009.09279)
- DPy (MSR 2025): [MSR page](https://2025.msrconf.org/details/msr-2025-data-and-tool-showcase-track/2/DPy-Code-Smells-Detection-Tool-for-Python); PyExamine: [arXiv 2501.18327](https://arxiv.org/html/2501.18327v1)
- Suryanarayana, Samarthyam and Sharma, *Refactoring for Software Design Smells*: [O'Reilly](https://www.oreilly.com/library/view/refactoring-for-software/9780128013977/), [ICSE 2014 tutorial](https://www.slideshare.net/slideshow/refactoring-for-software-design-smells-icse-2014-tutorial/35564821)
- Snelting and Tip, class hierarchies via concept analysis: [FSE 1998](https://pp.ipd.kit.edu/uploads/publikationen/snelting98fse.pdf), [TOPLAS 2000](https://i44vm2.informatik.kit.edu/uploads/publikationen/snelting00toplas.pdf)
- JDeodorant type-checking smells: [CSMR 2008](https://bibtex.github.io/CSMR-2008-TsantalisCC.html)
- Clone taxonomy and type-4 clones: [clone benchmarking survey](https://arxiv.org/pdf/2006.15682), [functionally similar clones](https://peerj.com/articles/cs-49)
- C3 conceptual cohesion: [Marcus, Poshyvanyk and Ferenc](https://www.inf.u-szeged.hu/~ferenc/publication/mpf08)
- QMOOD: [Bansiya and Davis 2002](https://www.bohrium.com/paper-details/a-hierarchical-model-for-object-oriented-design-quality-assessment/812458492622274561-2431)
- Fowler, knowledge level: [Analysis Patterns](https://martinfowler.com/books/ap.html), [Open University summary](https://www.open.edu/openlearn/science-maths-technology/computing-ict/software-development-enterprise-systems/content-section-7.4)
- Moose/FAMIX: [Wikipedia](https://en.wikipedia.org/wiki/Moose_(analysis)), [Ducasse et al.](https://www.inf.usi.ch/lanza/Downloads/Duca2000b.pdf)
- Pyright type completeness: [typing docs](https://typing.python.org/en/latest/reference/quality.html), [Pyrefly NumPy case](https://pyrefly.org/blog/numpy-type-completeness/)
- Google Tricorder: [paper](https://www.cs.umd.edu/class/spring2019/cmsc414/papers/tricorder-building-a-program-analysis-ecosystem.pdf), [CACM 2018](https://cacm.acm.org/magazines/2018/4/226371-lessons-from-building-static-analysis-tools-at-google/pdf), [SWE book ch. 20](https://abseil.io/resources/swe-book/html/ch20.html)
- Google AutoCommenter: [arXiv 2405.13565](https://arxiv.org/abs/2405.13565), [Google Research](https://research.google/pubs/ai-assisted-assessment-of-coding-practices-in-industrial-code-review/)
- Meta Fixit 2 and LibCST: [Meta engineering](https://engineering.fb.com/2023/08/07/developer-tools/fixit-2-linter-meta/), [LibCST](https://github.com/Instagram/LibCST), [SeatGeek](https://chairnerd.seatgeek.com/refactoring-python-with-libcst)
- OpenRewrite / Moderne: [docs](https://docs.openrewrite.org), [SD Times on Python support](https://sdtimes.com/softwaredev/moderne-adds-python-support-to-its-openrewrite-code-refactoring-platform/), [FINOS on agents](https://www.finos.org/blog/open-source-auto-refactoring-meets-ai-agent-to-modernize-fintech-software-at-scale)
- CodeScene Code Health: [Code Red, arXiv 2203.04374](https://arxiv.org/abs/2203.04374), [follow-up, arXiv 2401.13407](https://arxiv.org/html/2401.13407v1)
- Nanopass: [Keep and Dybvig, ICFP 2013](https://www.cs.tufts.edu/~nr/cs257/archive/icfp13.pdf), [Sarkar et al., JFP 2005](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/1E378B9B451270AF6A155FA0C21C04A3/S0956796805005605a.pdf/educational-pearl-a-nanopass-framework-for-compiler-education.pdf)
- Cited from general knowledge, not re-checked in this session: Reiter and Dale's NLG pipeline, CodeQL, Glean, Kythe, Martin's package metrics, Fowler's refactoring catalogue, multiple dispatch and Rust associated types.
