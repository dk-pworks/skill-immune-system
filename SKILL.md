---
name: skill-immune-system
author: DK PWORKS
description: Scan an installed agent skill library for silent conflicts — duplicate skills that steal each other's runs, contradictory core rules, weak triggers — and produce a health score, conflict map, canary tests and repair plan. Use when many skills are installed, when the agent ignores a skill's rules, after installing skill packs, or before publishing a skill library.
---

# Skill Immune System

**By DK PWORKS**

Installed skills silently fight. A similar skill can take over a run,
drop the original skill's core rules, and the task still looks done.
This skill is the immune system for a skill library: it fingerprints
every skill's core rules, maps conflicts, and gives a repair plan.

## When to use

- The agent ignores rules from a skill you installed
- You installed a skill pack, plugin, or copied a skill collection
- Your library grew past ~20 skills and behaviour feels unpredictable
- Before publishing or sharing a skill library with a team

## Workflow

1. Run the scanner on the library folder(s):
   `python3 scripts/skill_immune.py <skills-folder> --out report.md --json report.json`
2. Read the health score and conflict map. Fix in this order:
   contradictions first, then near-duplicates, then takeover risks.
3. Apply the priority constitution and write it into the affected
   skills: **Owner rules > team rules > personal skills > marketplace
   skills.** A lower skill must never silently override a higher rule.
4. For pairs that must coexist, sharpen both descriptions so triggers
   stop overlapping, and add one joint worked example that follows
   both skills' rules.
5. Run the canary test from the report for each repaired pair: ask for
   a task both skills claim, then ask which skill ran and which core
   rules it followed. A wrong or silent answer means takeover remains.
6. Re-scan. The health score must rise; keep the before/after reports.

## Rules

- Never delete a skill on the scanner's word alone. The report flags
  risk; the owner decides merge, quarantine, rename, or keep.
- Similarity is a signal, not proof. Confirm with the canary test
  before repairing a pair that works fine in practice.
- Contradictions need a human decision on which rule wins. Never let
  the agent choose silently.
- Local by default: the scanner reads SKILL.md / skill.yaml files on
  disk and uploads nothing. The only network use is `--check-url`,
  which fetches the SKILL.md URL the user gives it.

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

## Requirements

Python 3.8+, standard library only. Works with any SKILL.md-compatible
agent (Claude, Codex, Cursor, Gemini, Antigravity, and others) and with
libraries that keep metadata in `skill.yaml`.
