# goal-paths-split - standing rules

- The split carves the ported experiment's tree into parts; it does not move the experiment's commits, which predate main's packages layout.
- Every part is its own pull request that passes its tests alone, stacked on the part before it.
- The last part's tree equals the ported experiment's, so nothing is lost or added in the split.
- The goal feature stack (#376 to #381) moves onto the parts once they exist, based on the part that holds the code it changes.
- A change of the experiment that main already holds, such as plan-page-conflicts (#264), is left out of the parts.
