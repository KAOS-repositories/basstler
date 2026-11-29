<!-- basstler:structural-change-proposal -->

### What changes and why

Thread replies need their own template before intake can read them, so they become an item.

### Plan edits

```yaml
- item: thread-templates
  title: Every review-thread reply is a template
  track: templates
  recommended_model: sonnet
  depends_on:
  - github-post-templates
  change: added
- item: old-experiment
  change: removed
- item: feedback-intake
  track: intake
  plan: experiments
  change: moved
- item: proposal-template
  title: A structural change proposal names each edit
  notes: Parses back from a comment.
  change: rescoped
- item: feedback-intake
  depends_on:
  - proposal-template
  - thread-templates
  change: dependencies-rewired
```
