# Examples

`sample-library/` contains three synthetic skills. `commit-guard` and
`commit-helper` claim the same job and hold opposite rules about the
main branch; `travel-planner` is unrelated and must stay clean.

```bash
python3 scripts/skill_immune.py examples/sample-library
```

Expected: 3 skills scanned, 1 conflict pair, 1 contradiction.
