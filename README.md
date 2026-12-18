# Skill Immune System

**By DK PWORKS**

Your AI agent's skills are silently fighting each other. This tool finds
the fights — before they break your rules.

## Why

Research on 20,947 repositories found nearly 1 in 4 installed agent
skills sits beside another skill doing the same job, a similar skill
steals 1 in 5 runs, and over one-third of the original skill's core
rules get lost — while the task still looks "done," so nobody notices.
Another study found skill rules are followed 93–99% when a skill runs
alone, but only 61–62% when a same-job skill is loaded beside it.

Skill Immune System scans your whole library and reports:

- **Health score** (0–100) for the library
- **Conflict map** — duplicate and takeover-risk skill pairs
- **Core-rule fingerprints** — the must/never/always rules of each skill
- **Contradictions** — pairs whose core rules directly oppose each other
- **Canary tests** — prompts that reveal which skill actually runs
- **Repair plan** — merge, quarantine, rename, sharpen, or add a joint
  worked example, pair by pair
- **Conflict clusters** — whole groups of fighting skills, not just pairs
- **Severity score** per pair (CRITICAL / HIGH / MEDIUM / WATCH) with shared-trigger evidence
- **Joint worked example** generator for pairs that must coexist
- **Baseline compare** — prove health improved after repair
- **HTML report** — visual health dashboard
- **Conflict hubs** — the few skills causing most fights, fix these first
- **Quarantine plan** — fewest skills to set aside to resolve most conflicts
- **Exclusive core rules at risk** — exactly what takeover would silently drop
- **Per-skill quality score** and library fingerprint
- **Repair draft, health badge, CI gate** (`--repair-out`, `--badge`, `--fail-under`)
- **Vaccine mode** — test any new skill against your library BEFORE installing it: SAFE / WARN / BLOCK
- **Takeover prediction** — which skill will win each fight, and whose rules get dropped
- **Clone detection** — full-body similarity, not just descriptions
- **Prescription** — ordered action list by impact and effort
- **Conflict graph + health history** — see fights, track health over time
- **Doctor mode** — one command, full checkup, grade A–F, prescription
- **Heal copy** — copies your library, quarantines conflict hubs, re-scans, and proves health improved; original never touched
- **Skill passport** — genome, quality, core rules, conflicts and verdict for every skill
- **Antibody memory** — learns recurring conflicts across scans, flags chronic ones
- **Canary suite, CSV, graph, badge, history, CI gate** — every export a team needs
- **Scale proof** — 1,000 synthetic skills scanned in about 3 seconds
- **Runtime guard** — check a live task prompt against the skill the agent picked: SAFE, WARN, or TAKEOVER with the predicted leader
- **Semantic brain** — synonym expansion plus character-trigram similarity catches same-meaning skills written in different words
- **Outcome learning** — record real results, track prediction accuracy, sharpen over time
- **Evolution simulator** — simulate repair mutations and rank them before touching any file
- **Auto-rewrite heal** — writes boundary lines into conflicted skills in a healed copy and re-scans
- **Marketplace shield** — vaccine-test any SKILL.md URL before download or install
- **Priority constitution** — Owner rules > team rules > personal
  skills > marketplace skills

## Installation

Copy this folder into your agent's skills directory, or just run the
script directly. Python 3.8+, standard library only. Local by default —
the only network use is `--check-url`, which fetches the SKILL.md URL
you give it.

## Usage

```bash
python3 scripts/skill_immune.py ~/.claude/skills --out report.md --json report.json
```

Try it on the included sample library (one planted conflict):

```bash
python3 scripts/skill_immune.py examples/sample-library
python3 tests/test_skill_immune.py
```

## Options

| Option | Meaning | Default |
|---|---|---|
| `--out PATH` | Markdown report path | `skill-immune-report.md` |
| `--json PATH` | Also write a JSON report | off |
| `--threshold 0-1` | Similarity needed to flag a pair | `0.60` |
| `--html PATH` | Also write a visual HTML report | off |
| `--baseline PATH` | Compare against a previous JSON report | off |
| `--repair-out PATH` | Ready-to-apply repair draft (boundary lines + joint examples) | off |
| `--badge PATH` | Health badge SVG for your README | off |
| `--fail-under N` | CI gate: exit 1 if health is below N | off |
| `--check-new FOLDER` | Vaccine mode: SAFE / WARN / BLOCK before installing | off |
| `--doctor` | One-command full checkup with grade A–F | off |
| `--heal-copy DIR` | Copy library, quarantine hubs, re-scan, prove healing (original untouched) | off |
| `--canary-out PATH` | Canary test suite for every conflict pair | off |
| `--csv PATH` | Conflict pairs as CSV | off |
| `--antibody PATH` | Antibody memory: learn recurring and chronic conflicts | off |
| `--benchmark N` | Scale proof with N synthetic skills | off |
| `--guard PROMPT --chosen SKILL` | Runtime guard: SAFE / WARN / TAKEOVER for a live task | off |
| `--learn FILE --actual SKILL` | Outcome learning: accuracy tracking from real results | off |
| `--evolve` | Evolution simulator: rank repair mutations before applying | off |
| `--rewrite-heal DIR` | Auto-rewrite boundary lines into a healed copy | off |
| `--check-url URL` | Marketplace shield: vaccine-test a SKILL.md URL | off |
| `--version` | Print version | off |
| `--graph PATH` | Conflict graph export (DOT) | off |
| `--history PATH` | Append health score to a history file | off |

## Privacy

Local by default. The scanner reads `SKILL.md` / `skill.yaml` files on
disk and writes the report where you tell it. Nothing is uploaded. The
one exception is `--check-url`: it downloads the SKILL.md from the URL
you pass so it can vaccine-test it before you install anything.

## Licence

MIT — see [LICENSE](LICENSE).
