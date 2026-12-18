# Changelog

## 1.0.0 — 2026-12-18

- First release by DK PWORKS.
- Library scanner: core-rule fingerprints, IDF-weighted trigger
  similarity, conflict map, contradiction detection, weak-description
  flags, health score, canary tests and repair plan.
- Reads SKILL.md frontmatter and skill.yaml metadata.
- Sample library with a planted conflict; 8/8 tests pass.

## 2.0.0 — 2026-12-18

- Conflict clusters: whole groups of fighting skills with one-primary advice.
- Severity score and label per pair, with shared-trigger evidence.
- Joint worked-example generator for pairs that must coexist.
- Duplicate-name and description-quality checks.
- Baseline compare (`--baseline`) and visual HTML report (`--html`).
- 14/14 tests pass. Real-library proof: 662 skills, health 95/100,
  42 skills in 37 pairs across 14 clusters, 0 contradictions.

## 3.0.0 — 2026-12-18

- Conflict hubs and greedy quarantine plan (fewest skills, most fights resolved).
- Exclusive core rules at risk per pair — what takeover would silently drop.
- Per-skill quality score, average quality, library fingerprint.
- Repair draft generator, health badge SVG, CI gate (`--fail-under`).
- 21/21 tests pass.

## 4.0.0 — 2026-12-18

- Vaccine mode (`--check-new`): SAFE / WARN / BLOCK verdict before installing
  any new skill into a library.
- Takeover prediction per pair: predicted winner, win chance, loser rules at risk.
- Clone detection via full-body similarity; per-skill genome hash.
- Prescription: ordered repair actions by impact and effort.
- Conflict graph export (DOT) and health history tracking.
- 27/27 tests pass.

## 5.0.0 — 2026-12-18 (Final)

- Doctor mode: one-command checkup, grade A-F, prescription.
- Heal copy: copies the library, quarantines conflict hubs, re-scans and
  proves healing with before/after numbers. Original never touched.
  Real-library proof: health 95 -> 97, conflict pairs 37 -> 14.
- Skill passport for every skill; antibody memory for chronic conflicts.
- Canary suite, CSV export, benchmark scale proof (1,000 skills ~3s).
- 36/36 tests pass. Complete system: scan, predict, vaccinate, heal, prove.

## 6.0.0 — 2026-12-18 (Last Stage)

- Runtime guard: live prompt + chosen skill -> SAFE / WARN / TAKEOVER,
  with predicted leader and ranked matches.
- Semantic similarity: synonym expansion + character trigrams.
- Outcome learning with prediction-accuracy tracking.
- Evolution simulator: repair mutations ranked before applying.
- Auto-rewrite heal: boundary lines written into a healed copy.
- Marketplace shield: vaccine-test a SKILL.md URL; direct contradiction
  scan in vaccine mode regardless of similarity.
- 43/43 tests pass.
