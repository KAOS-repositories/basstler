# basstler docs - standing rules

- The site is built by Sphinx directly, with MyST Markdown, the Shibuya theme, sphinx-design, mermaid, bibtex and autoapi; never Jupyter Book, whose team no longer maintains its Sphinx engine.
- Docs tooling lives in a `docs` dependency group of the workspace root, never in a distribution's requirements; ask the owner before adding a dependency.
- A page is one small chunk: one idea, following its page kind's template from the documentation rules; a page that outgrows the template's size is split.
- A fact the code declares - a distribution's name, layer, requirements, commands, skills - is generated onto the page from the code, never retyped.
- The docs say what basstler automates and where it stops and hands the decision to a person; never present it as replacing review or the developer.
- The story and the vision are the owner's words: a session drafts them, and only wording the owner approved lands.
- Every docs pull request builds the site with warnings as errors and passes `basstler code-rules check`; the site deploys only from main.
- Each page lands as a small pull request of its own, reviewable in one sitting: the site practises what it describes.
- An interactive part stays readable without JavaScript, honours reduced motion, is reachable by keyboard, and adds no JavaScript framework or build step.
- A checkable part of the style is a checker; the part a reader judges is /docs-review's, and neither is restated in the other.
- Colours, type and spacing come from the theme's tokens, in light and dark; diagrams are mermaid or generated, never a hand-drawn image nobody can update.
- A docs-only pull request is a patch release; the rules, the checkers and the skill are release:minor.
