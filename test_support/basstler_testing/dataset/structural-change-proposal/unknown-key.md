<!-- basstler:structural-change-proposal -->

### What changes and why

An item is added with its dependency's key misspelled.

### Plan edits

```yaml
- item: thread-templates
  title: Every review-thread reply is a template
  track: templates
  recommended_model: sonnet
  depends-on:
  - github-post-templates
  change: added
```
