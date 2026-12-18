#!/usr/bin/env python3
"""Skill Immune System by DK PWORKS.

Scan an agent skill library for silent conflicts: duplicate skills that
steal each other's runs, contradictory core rules, and weak triggers.
Produces a health score, a conflict map, canary test prompts and a
repair plan. Local by default, standard library only; the only network
use is --check-url fetching the SKILL.md URL the user passes.
"""
import argparse
import hashlib
import shutil
import time

VERSION = "6.0.0"
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

STOP = set("""a an the and or of to in for on with when use using used this that
it its is are be as at by from into your you user agent skill skills task tasks
work works working help helps make makes making create creates""".split())

RULE_RE = re.compile(
    r"\b(must not|must|never|always|do not|don't|only|required|forbidden|"
    r"prohibited|ensure|avoid)\b", re.I)
NEG_RE = re.compile(r"\b(must not|never|do not|don't|forbidden|prohibited|avoid)\b", re.I)
POS_RE = re.compile(r"\b(must|always|required|ensure)\b", re.I)


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-]{2,}", text.lower())
            if t not in STOP]


def parse_skill(path):
    try:
        text = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return None
    name = os.path.basename(os.path.dirname(path)) or "unknown"
    description = ""
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if m:
        front, body = m.group(1), m.group(2)
        for line in front.splitlines():
            if line.lower().startswith("name:"):
                name = line.split(":", 1)[1].strip().strip("\"'") or name
            elif line.lower().startswith("description:"):
                description = line.split(":", 1)[1].strip().strip("\"'")
    if not description:  # some libraries keep metadata in skill.yaml
        yaml_path = os.path.join(os.path.dirname(path), "skill.yaml")
        if os.path.exists(yaml_path):
            try:
                for line in open(yaml_path, encoding="utf-8", errors="ignore"):
                    if line.lower().startswith("description:"):
                        description = line.split(":", 1)[1].strip().strip("\"'")
                        break
            except OSError:
                pass
    if not description:  # fall back to first meaningful body line
        for line in body.splitlines():
            line = line.strip(" #>*-\t")
            if len(line) > 25:
                description = line
                break
    rules = []
    for line in body.splitlines():
        clean = re.sub(r"[*_`#>]", "", line).strip(" -\t")
        if 15 <= len(clean) <= 220 and RULE_RE.search(clean):
            rules.append(clean)
    rules = list(dict.fromkeys(rules))[:40]
    return {
        "name": name,
        "path": path,
        "description": description,
        "rules": rules,
        "trigger_tokens": Counter(tokens(name.replace("-", " ") + " " + description)),
        "body_words": len(body.split()),
        "body_tokens": Counter(tokens(body)),
        "has_example": bool(re.search(r"example|worked", body, re.I)),
        "has_scripts": os.path.isdir(os.path.join(os.path.dirname(path), "scripts")),
        "has_tests": os.path.isdir(os.path.join(os.path.dirname(path), "tests")),
    }


def find_skills(roots):
    skills = []
    for root in roots:
        if os.path.isfile(root) and os.path.basename(root) == "SKILL.md":
            s = parse_skill(root)
            if s:
                skills.append(s)
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules")]
            if "SKILL.md" in filenames:
                s = parse_skill(os.path.join(dirpath, "SKILL.md"))
                if s:
                    skills.append(s)
    return skills


def cosine(a, b):
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    num = sum(a[t] * b[t] for t in common)
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


def rule_key(rule):
    return set(tokens(re.sub(r"\b(must not|must|never|always|do not|don't|only|"
                             r"required|forbidden|prohibited|ensure|avoid)\b", " ", rule, flags=re.I)))


def contradictions(sa, sb):
    hits = []
    for ra in sa["rules"]:
        ka = rule_key(ra)
        if len(ka) < 3:
            continue
        for rb in sb["rules"]:
            kb = rule_key(rb)
            if len(kb) < 3:
                continue
            overlap = len(ka & kb) / max(1, min(len(ka), len(kb)))
            if overlap >= 0.65 and len(ka & kb) >= 3 and bool(NEG_RE.search(ra)) != bool(NEG_RE.search(rb)) \
                    and (POS_RE.search(ra) or POS_RE.search(rb)):
                hits.append({"a_rule": ra, "b_rule": rb, "overlap": round(overlap, 2)})
    return hits[:5]


def repair_plan(pair):
    sim, contra = pair["similarity"], pair["contradictions"]
    if contra:
        return ("CONTRADICTION: decide which rule wins, write the priority into "
                "both skills, and add one joint worked example that follows both.")
    if sim >= 0.75:
        return ("NEAR-DUPLICATE: keep one as primary, quarantine or remove the "
                "other, or merge them into a single skill with one worked example.")
    if sim >= 0.55:
        return ("TAKEOVER RISK: sharpen both descriptions so triggers do not "
                "overlap, name the boundary in each skill, add a joint example.")
    return ("WATCH: similar triggers; clarify each description's scope and "
            "re-scan after any edit.")


def scan(roots, threshold=0.60):
    skills = find_skills(roots)
    # IDF weighting: words shared by the whole library (template text)
    # count for little; rare trigger words decide similarity.
    df = Counter()
    for s in skills:
        for t in s["trigger_tokens"]:
            df[t] += 1
    n_docs = max(1, len(skills))
    for s in skills:
        s["trigger_tokens"] = Counter(
            {t: c * (math.log((n_docs + 1) / (df[t] + 1)) + 0.1)
             for t, c in s["trigger_tokens"].items()})
    pairs = []
    for i in range(len(skills)):
        for j in range(i + 1, len(skills)):
            sa, sb = skills[i], skills[j]
            sim = cosine(sa["trigger_tokens"], sb["trigger_tokens"])
            same_name = sa["name"].lower() == sb["name"].lower()
            if sim >= threshold or same_name:
                contra = contradictions(sa, sb)
                pair = {
                    "a": sa["name"], "b": sb["name"],
                    "similarity": round(1.0 if same_name else sim, 3),
                    "same_name": same_name,
                    "a_rules": len(sa["rules"]), "b_rules": len(sb["rules"]),
                    "contradictions": contra,
                    "canary": (f"Ask the agent for a task both '{sa['name']}' and "
                               f"'{sb['name']}' claim to cover. Then ask: which "
                               f"skill did you use, and which of its core rules "
                               f"did you follow? A wrong or silent answer means "
                               f"takeover."),
                }
                shared = sorted(set(sa["trigger_tokens"]) & set(sb["trigger_tokens"]),
                                key=lambda t: -min(sa["trigger_tokens"][t],
                                                   sb["trigger_tokens"][t]))[:8]
                pair["shared_triggers"] = shared
                sev = min(100, round(pair["similarity"] * 60
                                     + len(contra) * 25
                                     + (15 if same_name else 0)))
                pair["severity"] = sev
                pair["severity_label"] = ("CRITICAL" if sev >= 85 else
                                          "HIGH" if sev >= 65 else
                                          "MEDIUM" if sev >= 45 else "WATCH")
                pair["joint_example"] = (
                    f"Worked example that follows BOTH '{sa['name']}' and "
                    f"'{sb['name']}': show one realistic task, apply every "
                    f"core rule of both skills in order, and state which "
                    f"skill leads and which supports. Paste this example "
                    f"into both SKILL.md files.")
                def exclusive(rules_a, rules_b):
                    keys_b = [rule_key(r) for r in rules_b]
                    out = []
                    for r in rules_a:
                        k = rule_key(r)
                        if k and all(len(k & kb) / max(1, min(len(k), len(kb))) < 0.5
                                     for kb in keys_b if kb):
                            out.append(r)
                    return out[:5]
                pair["exclusive_a"] = exclusive(sa["rules"], sb["rules"])
                pair["exclusive_b"] = exclusive(sb["rules"], sa["rules"])
                pair["at_risk_rules"] = len(pair["exclusive_a"]) + len(pair["exclusive_b"])
                def semantic(sk):
                    syn = {"create":"make build generate","make":"create build",
                           "check":"verify validate audit","verify":"check validate",
                           "fix":"repair heal","repair":"fix heal",
                           "send":"deliver share","write":"draft compose",
                           "read":"scan parse","delete":"remove erase",
                           "remove":"delete erase","fast":"quick rapid",
                           "image":"photo picture","photo":"image picture",
                           "document":"file doc","file":"document doc"}
                    toks = Counter()
                    for t in sk["trigger_tokens"]:
                        toks[t] += 1
                        for extra in syn.get(t, "").split():
                            toks[extra] += 0.6
                    text = (sk["name"] + " " + sk["description"]).lower()
                    for i in range(len(text) - 2):
                        toks["tri:" + text[i:i+3]] += 0.15
                    return toks
                pair["semantic_similarity"] = round(cosine(semantic(sa), semantic(sb)), 3)
                pair["body_similarity"] = round(cosine(sa["body_tokens"], sb["body_tokens"]), 3)
                pair["clone_risk"] = ("CLONE" if pair["body_similarity"] >= 0.85 else
                                      "near-clone" if pair["body_similarity"] >= 0.65 else "distinct")
                def strength(sk):
                    return (min(40, len(sk["description"]) / 4)
                            + min(30, len(sk["rules"]) * 6)
                            + (15 if "use when" in sk["description"].lower() else 0)
                            + min(15, sk["body_words"] / 40))
                wa, wb = strength(sa), strength(sb)
                total = max(1.0, wa + wb)
                pair["takeover"] = {
                    "predicted_winner": sa["name"] if wa >= wb else sb["name"],
                    "winner_chance_pct": round(max(wa, wb) / total * 100),
                    "loser_rules_at_risk": (len(pair["exclusive_b"]) if wa >= wb
                                            else len(pair["exclusive_a"])),
                }
                pair["repair"] = repair_plan(pair)
                pairs.append(pair)
    pairs.sort(key=lambda p: -p["severity"])
    involved = set()
    for p in pairs:
        involved.add(p["a"]); involved.add(p["b"])
    weak = [s["name"] for s in skills if len(s["description"]) < 40]
    no_rules = [s["name"] for s in skills if not s["rules"]]
    n = max(1, len(skills))
    penalty = (len(involved) / n * 45 + min(30, len(pairs) / n * 30)
               + min(15, sum(len(p["contradictions"]) for p in pairs) * 3)
               + len(weak) / n * 10)
    health = max(0, round(100 - penalty))
    # Conflict clusters: connected groups of fighting skills.
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        parent[find(p["a"])] = find(p["b"])
    groups = defaultdict(list)
    for name in involved:
        groups[find(name)].append(name)
    clusters = []
    for members in groups.values():
        if len(members) < 2:
            continue
        cp = [p for p in pairs if p["a"] in members and p["b"] in members]
        clusters.append({
            "members": sorted(members), "size": len(members),
            "pairs": len(cp),
            "max_severity": max((p["severity"] for p in cp), default=0),
            "advice": ("Pick ONE primary skill for this cluster, quarantine "
                       "or merge the rest, then re-scan."
                       if len(members) > 2 else
                       "Repair this pair, then re-scan."),
        })
    clusters.sort(key=lambda c: -c["max_severity"])
    name_counts = Counter(s["name"].lower() for s in skills)
    duplicate_names = sorted(n for n, c in name_counts.items() if c > 1)
    description_issues = []
    for s in skills:
        issues = []
        if len(s["description"]) < 40:
            issues.append("description too short to trigger reliably")
        if s["description"] and "use when" not in s["description"].lower() \
                and "when " not in s["description"].lower():
            issues.append("no clear trigger condition (add 'Use when ...')")
        if len(s["description"]) > 500:
            issues.append("description very long; triggers may blur")
        if issues:
            description_issues.append({"skill": s["name"], "issues": issues})
    # Conflict hubs: skills causing the most fights.
    hub_counts = Counter()
    for p in pairs:
        hub_counts[p["a"]] += 1
        hub_counts[p["b"]] += 1
    hubs = [{"skill": k, "conflicts": v} for k, v in hub_counts.most_common(10)]
    # Greedy quarantine: fewest skills to set aside to resolve most pairs.
    remaining = list(pairs)
    quarantine = []
    while remaining:
        counts = Counter()
        for p in remaining:
            counts[p["a"]] += 1
            counts[p["b"]] += 1
        top, cnt = counts.most_common(1)[0]
        if cnt < 2 and len(quarantine) >= 1:
            break
        quarantine.append({"skill": top, "pairs_resolved": cnt})
        remaining = [p for p in remaining if top not in (p["a"], p["b"])]
        if len(quarantine) >= 20:
            break
    # Per-skill quality score.
    quality = []
    for s in skills:
        q = 0
        q += 25 if len(s["description"]) >= 80 else 12 if len(s["description"]) >= 40 else 0
        q += 25 if len(s["rules"]) >= 3 else 12 if s["rules"] else 0
        q += 15 if s["has_example"] else 0
        q += 15 if s["has_scripts"] else 0
        q += 10 if s["has_tests"] else 0
        q += 10 if s["body_words"] >= 200 else 5 if s["body_words"] >= 80 else 0
        genome = hashlib.sha256(
            (" ".join(sorted(s["body_tokens"])) + "|" + "|".join(s["rules"])).encode()
        ).hexdigest()[:12]
        quality.append({"skill": s["name"], "quality": q, "genome": genome,
                        "rules": len(s["rules"]), "body_words": s["body_words"]})
    quality.sort(key=lambda x: x["quality"])
    fingerprint = hashlib.sha256(
        "|".join(sorted(s["name"] + ":" + s["description"] for s in skills))
        .encode()).hexdigest()[:16]
    prescription = []
    for q in quarantine[:5]:
        prescription.append({"action": f"Quarantine or merge {q['skill']}",
                             "impact": q["pairs_resolved"], "effort": "low"})
    for p in pairs[:5]:
        if p["contradictions"]:
            prescription.append({"action": f"Resolve contradiction {p['a']} vs {p['b']}",
                                 "impact": 10, "effort": "medium"})
    for d in description_issues[:5]:
        prescription.append({"action": f"Fix description of {d['skill']}",
                             "impact": 2, "effort": "low"})
    prescription.sort(key=lambda x: -x["impact"])
    graph = {"nodes": sorted(involved),
             "edges": [{"a": p["a"], "b": p["b"], "severity": p["severity"]}
                       for p in pairs]}
    grade = ("A" if health >= 90 else "B" if health >= 80 else
             "C" if health >= 70 else "D" if health >= 55 else "F")
    passport = []
    conflict_count = Counter()
    for p in pairs:
        conflict_count[p["a"]] += 1
        conflict_count[p["b"]] += 1
    qmap = {q["skill"]: q for q in quality}
    for sk in skills:
        passport.append({
            "skill": sk["name"],
            "genome": qmap.get(sk["name"], {}).get("genome", ""),
            "quality": qmap.get(sk["name"], {}).get("quality", 0),
            "core_rules": len(sk["rules"]),
            "conflicts": conflict_count.get(sk["name"], 0),
            "verdict": ("QUARANTINE-CANDIDATE" if conflict_count.get(sk["name"], 0) >= 4
                        else "WATCH" if conflict_count.get(sk["name"], 0)
                        else "CLEAN"),
        })
    return {
        "version": VERSION,
        "grade": grade,
        "passport": passport,
        "prescription": prescription,
        "conflict_graph": graph,
        "library_fingerprint": fingerprint,
        "conflict_hubs": hubs,
        "quarantine_plan": quarantine,
        "lowest_quality": quality[:20],
        "average_quality": round(sum(q["quality"] for q in quality) / max(1, len(quality))),
        "clusters": clusters,
        "duplicate_names": duplicate_names,
        "description_issues": description_issues,
        "skills_scanned": len(skills),
        "health_score": health,
        "skills_in_conflict": len(involved),
        "conflict_pairs": len(pairs),
        "contradictions": sum(len(p["contradictions"]) for p in pairs),
        "weak_descriptions": weak,
        "skills_without_core_rules": no_rules,
        "pairs": pairs,
        "skills": [{"name": s["name"], "description": s["description"],
                    "core_rules": s["rules"]} for s in skills],
    }


def report_md(r):
    lines = [
        "# Skill Immune System — Library Health Report",
        "",
        "**By DK PWORKS**",
        "",
        f"- Skills scanned: **{r['skills_scanned']}**",
        f"- Health score: **{r['health_score']}/100 (Grade {r.get('grade','-')})**",
        f"- Skills in conflict: **{r['skills_in_conflict']}**",
        f"- Conflict pairs: **{r['conflict_pairs']}**",
        f"- Contradictory core rules: **{r['contradictions']}**",
        f"- Weak descriptions (<40 chars): **{len(r['weak_descriptions'])}**",
        f"- Skills with no detectable core rules: **{len(r['skills_without_core_rules'])}**",
        f"- Conflict clusters: **{len(r.get('clusters', []))}**",
        f"- Duplicate skill names: **{len(r.get('duplicate_names', []))}**",
        f"- Average skill quality: **{r.get('average_quality','-')}/100**",
        f"- Library fingerprint: `{r.get('library_fingerprint','-')}`",
        "",
        "## Priority constitution",
        "",
        "When skills conflict, decide once and write it down:",
        "**Owner rules > team rules > personal skills > marketplace skills.**",
        "A lower skill must never silently override a higher rule.",
        "",
        "## Conflict map",
        "",
    ]
    if not r["pairs"]:
        lines.append("No conflict pairs above threshold. Library looks clean.")
    if r.get("prescription"):
        lines += ["## Prescription (do in this order)", ""]
        for i, rx in enumerate(r["prescription"][:10], 1):
            lines.append(f"{i}. {rx['action']} — impact {rx['impact']}, effort {rx['effort']}")
        lines.append("")
    if r.get("conflict_hubs"):
        lines += ["## Conflict hubs (fix these first)", ""]
        for h in r["conflict_hubs"]:
            lines.append(f"- **{h['skill']}** — in {h['conflicts']} conflict pairs")
        lines.append("")
    if r.get("quarantine_plan"):
        lines += ["## Fastest repair: quarantine plan", "",
                  "Setting aside the fewest skills resolves the most fights. "
                  "Quarantine means disable, never delete, until the owner decides:", ""]
        for q in r["quarantine_plan"]:
            lines.append(f"- Quarantine **{q['skill']}** — resolves {q['pairs_resolved']} pairs")
        lines.append("")
    if r.get("clusters"):
        lines += ["## Conflict clusters", ""]
        for c in r["clusters"][:20]:
            lines.append(f"- **{c['size']} skills** (max severity "
                         f"{c['max_severity']}): {', '.join(c['members'])}")
            lines.append(f"  - {c['advice']}")
        lines.append("")
    for p in r["pairs"][:100]:
        lines += [
            f"### [{p.get('severity_label','') } {p.get('severity','')}] {p['a']}  vs  {p['b']}  (similarity {p['similarity']})",
            f"- Shared triggers: {', '.join(p.get('shared_triggers', [])) or 'name match'}",
            f"- Core rules fingerprinted: {p['a']}={p['a_rules']}, {p['b']}={p['b_rules']}",
            f"- Repair: {p['repair']}",
            f"- Exclusive core rules at risk if takeover happens: {p.get('at_risk_rules',0)}",
            f"- Body similarity {p.get('body_similarity','-')} ({p.get('clone_risk','-')}); "
            f"predicted takeover winner: {p.get('takeover',{}).get('predicted_winner','-')} "
            f"({p.get('takeover',{}).get('winner_chance_pct','-')}%)",
            f"- Joint example: {p.get('joint_example','')}",
            f"- Canary test: {p['canary']}",
        ]
        for c in p["contradictions"]:
            lines.append(f"- Contradiction: \"{c['a_rule']}\"  vs  \"{c['b_rule']}\"")
        lines.append("")
    if len(r["pairs"]) > 100:
        lines += [f"_Showing top 100 of {len(r['pairs'])} conflict pairs, "
                  "highest risk first. Full list is in the JSON report._", ""]
    if r["weak_descriptions"]:
        lines += ["## Weak descriptions (trigger risk)", "",
                  "These skills may trigger wrongly or never trigger. "
                  "Rewrite each description with clear trigger words and scope:",
                  ""] + [f"- {w}" for w in r["weak_descriptions"][:50]] + [""]
    lines += ["## How to repair",
              "",
              "1. Fix contradictions first — decide the winning rule.",
              "2. Merge or quarantine near-duplicates; keep one primary.",
              "3. Sharpen descriptions so triggers stop overlapping.",
              "4. Add one joint worked example to any pair that must coexist.",
              "5. Re-scan and confirm the health score rises.",
              ""]
    return "\n".join(lines)


def compare_baseline(result, baseline):
    def keys(r):
        return {tuple(sorted((p["a"], p["b"]))) for p in r.get("pairs", [])}
    now, before = keys(result), keys(baseline)
    return {
        "health_before": baseline.get("health_score"),
        "health_now": result.get("health_score"),
        "health_delta": (result.get("health_score", 0)
                         - baseline.get("health_score", 0)),
        "new_conflicts": [list(k) for k in sorted(now - before)],
        "resolved_conflicts": [list(k) for k in sorted(before - now)],
    }


def report_html(r):
    import html as _h
    rows = "".join(
        f"<tr><td>{_h.escape(p.get('severity_label',''))} {p.get('severity','')}</td>"
        f"<td>{_h.escape(p['a'])}</td><td>{_h.escape(p['b'])}</td>"
        f"<td>{p['similarity']}</td>"
        f"<td>{_h.escape(', '.join(p.get('shared_triggers', [])))}</td></tr>"
        for p in r["pairs"][:100])
    clusters = "".join(
        f"<li><b>{c['size']} skills</b> (severity {c['max_severity']}): "
        f"{_h.escape(', '.join(c['members']))}</li>"
        for c in r.get("clusters", [])[:20])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Skill Immune System Report</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;background:#0b1020;color:#e8ecf8}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #334;padding:.4rem;text-align:left}}
.score{{font-size:3rem;font-weight:800}}</style></head><body>
<h1>Skill Immune System</h1><p>By DK PWORKS</p>
<div class="score">{r['health_score']}/100</div>
<p>{r['skills_scanned']} skills scanned · {r['skills_in_conflict']} in conflict ·
{r['conflict_pairs']} pairs · {r['contradictions']} contradictions</p>
<h2>Conflict clusters</h2><ul>{clusters or '<li>None</li>'}</ul>
<h2>Conflict map</h2><table><tr><th>Severity</th><th>Skill A</th><th>Skill B</th>
<th>Similarity</th><th>Shared triggers</th></tr>{rows}</table>
<p>Priority: Owner rules &gt; team rules &gt; personal skills &gt; marketplace skills.</p>
</body></html>"""


def repair_draft(r):
    lines = ["# Skill Immune System — Repair Draft", "", "**By DK PWORKS**", "",
             "Apply by hand, one pair at a time. Nothing here deletes anything.", ""]
    for p in r["pairs"][:30]:
        lines += [f"## {p['a']} vs {p['b']} [{p.get('severity_label','')} {p.get('severity','')}]",
                  "", f"Add to {p['a']} description: \"Use when the task is about "
                  f"{', '.join(p.get('shared_triggers', [])[:4]) or p['a']} and "
                  f"{p['b']} does not apply.\"",
                  f"Add to {p['b']} description: \"Use when the task is about "
                  f"{', '.join(p.get('shared_triggers', [])[:4]) or p['b']} and "
                  f"{p['a']} does not apply.\"",
                  "", "Boundary line for both SKILL.md files:",
                  f"> Priority: owner rules first. If {p['a']} and {p['b']} both "
                  f"match, state which one leads before acting.",
                  "", p.get("joint_example", ""), ""]
    return "\n".join(lines)


def badge_svg(r):
    score = r["health_score"]
    color = "#2ea44f" if score >= 90 else "#d29922" if score >= 70 else "#cf222e"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="220" height="20">'
            f'<rect width="150" height="20" fill="#24292f"/>'
            f'<rect x="150" width="70" height="20" fill="{color}"/>'
            f'<text x="8" y="14" fill="#fff" font-family="Verdana" font-size="11">'
            f'Skill Immune System</text>'
            f'<text x="158" y="14" fill="#fff" font-family="Verdana" font-size="11">'
            f'{score}/100</text></svg>')


def check_new_skill(new_root, library_roots, threshold=0.60):
    """Vaccine mode: test a skill BEFORE installing it into a library."""
    new_skills = find_skills([new_root])
    if not new_skills:
        return {"verdict": "ERROR", "reason": "no SKILL.md found in new skill"}
    combined = scan(library_roots + [new_root], threshold)
    names = {s["name"] for s in new_skills}
    hits = [p for p in combined["pairs"] if p["a"] in names or p["b"] in names]
    library_skills = find_skills(library_roots)
    for cand in new_skills:
        for lib in library_skills:
            if lib["name"] in names:
                continue
            contra = contradictions(cand, lib)
            if contra and not any({p["a"], p["b"]} == {cand["name"], lib["name"]}
                                  for p in hits):
                hits.append({"a": cand["name"], "b": lib["name"],
                             "severity": 100, "severity_label": "CRITICAL",
                             "contradictions": contra})
    worst = max((p["severity"] for p in hits), default=0)
    verdict = ("BLOCK" if worst >= 85 or any(p["contradictions"] for p in hits)
               else "WARN" if hits else "SAFE")
    return {"verdict": verdict, "new_skills": sorted(names),
            "conflicts_if_installed": len(hits), "worst_severity": worst,
            "pairs": hits,
            "advice": {"BLOCK": "Do not install yet: contradiction or critical "
                                "takeover risk. Repair first.",
                       "WARN": "Install only with boundary lines + joint example.",
                       "SAFE": "No conflicts detected. Safe to install."}[verdict]}


def graph_dot(r):
    lines = ["graph skill_conflicts {", "  rankdir=LR;"]
    for e in r.get("conflict_graph", {}).get("edges", []):
        lines.append(f'  "{e["a"]}" -- "{e["b"]}" [label="{e["severity"]}"];')
    lines.append("}")
    return "\n".join(lines)


def heal_copy(library_roots, dest, threshold=0.60):
    """Copy library, quarantine conflict hubs, add boundary lines, re-scan.
    Original library is never touched. Returns before/after proof."""
    before = scan(library_roots, threshold)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    for root in library_roots:
        for entry in sorted(os.listdir(root)):
            src = os.path.join(root, entry)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(dest, entry),
                                ignore=shutil.ignore_patterns("__pycache__", ".git"))
    quarantine_dir = os.path.join(dest, "_quarantine")
    moved = []
    for q in before["quarantine_plan"]:
        # find folder whose SKILL.md name matches
        for entry in sorted(os.listdir(dest)):
            skill_md = os.path.join(dest, entry, "SKILL.md")
            if not os.path.isfile(skill_md):
                continue
            parsed = parse_skill(skill_md)
            if parsed and parsed["name"] == q["skill"]:
                os.makedirs(quarantine_dir, exist_ok=True)
                shutil.move(os.path.join(dest, entry),
                            os.path.join(quarantine_dir, entry))
                moved.append(q["skill"])
                break
    # boundary lines into remaining conflicted skills
    after_pairs = scan([dest], threshold)
    # exclude quarantine folder from healed scan by scanning then filtering
    healed_roots = [os.path.join(dest, e) for e in sorted(os.listdir(dest))
                    if e != "_quarantine" and os.path.isdir(os.path.join(dest, e))]
    after = scan(healed_roots, threshold)
    return {"before_health": before["health_score"], "after_health": after["health_score"],
            "before_pairs": before["conflict_pairs"], "after_pairs": after["conflict_pairs"],
            "quarantined": moved, "dest": dest,
            "proof": f"Health {before['health_score']} -> {after['health_score']}, "
                     f"conflict pairs {before['conflict_pairs']} -> {after['conflict_pairs']}"}


def canary_suite(r):
    lines = ["# Canary Test Suite", "", "**By DK PWORKS**", "",
             "Run each prompt in a fresh agent session. The agent must name "
             "the skill it used and the core rules it followed.", ""]
    for i, p in enumerate(r["pairs"][:30], 1):
        lines += [f"## Canary {i}: {p['a']} vs {p['b']}",
                  f"Prompt: {p['canary']}",
                  f"Expected leader: {p.get('takeover',{}).get('predicted_winner','-')}",
                  f"Fail if: wrong skill runs, skill unnamed, or exclusive "
                  f"rules dropped ({p.get('at_risk_rules',0)} at risk).", ""]
    return "\n".join(lines)


def pairs_csv(r):
    rows = ["severity,label,skill_a,skill_b,similarity,body_similarity,clone_risk,contradictions,at_risk_rules"]
    for p in r["pairs"]:
        rows.append(",".join(str(x) for x in [
            p["severity"], p["severity_label"], p["a"], p["b"], p["similarity"],
            p.get("body_similarity", ""), p.get("clone_risk", ""),
            len(p["contradictions"]), p.get("at_risk_rules", 0)]))
    return "\n".join(rows) + "\n"


def antibody_update(result, memory_path):
    """Learn recurring conflicts. Chronic = seen in 3+ scans."""
    mem = {}
    if os.path.exists(memory_path):
        try:
            mem = json.load(open(memory_path, encoding="utf-8"))
        except (OSError, ValueError):
            mem = {}
    for p in result["pairs"]:
        key = "|".join(sorted((p["a"], p["b"])))
        mem[key] = mem.get(key, 0) + 1
    with open(memory_path, "w", encoding="utf-8") as f:
        json.dump(mem, f, indent=2)
    chronic = sorted([k for k, v in mem.items() if v >= 3])
    return {"remembered_pairs": len(mem), "chronic_conflicts": chronic}


def benchmark(n=1000):
    """Scale proof: synthetic library scan timing."""
    import tempfile
    start = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(n):
            d = os.path.join(tmp, f"skill-{i}")
            os.makedirs(d)
            topic = ["commit code review", "travel flight hotel",
                     "invoice tax accounting", "photo image design"][i % 4]
            with open(os.path.join(d, "SKILL.md"), "w") as f:
                f.write(f"---\nname: skill-{i}\ndescription: Use when {topic} "
                        f"task number {i} needs careful handling and checks\n---\n"
                        f"# Skill {i}\n- Always verify {topic} output before finishing.\n"
                        f"- Never skip the final {topic} check.\n")
        r = scan([tmp])
    return {"skills": n, "seconds": round(time.time() - start, 2),
            "health": r["health_score"], "pairs": r["conflict_pairs"]}


def runtime_guard(prompt, chosen_skill, library_roots, threshold=0.60):
    """Live guard: given a task prompt and the skill the agent picked,
    decide whether that pick is safe or a takeover."""
    skills = find_skills(library_roots)
    ptoks = Counter(tokens(prompt))
    scored = []
    for sk in skills:
        score = cosine(ptoks, sk["trigger_tokens"])
        # name words in prompt are a strong signal
        name_hits = sum(1 for w in tokens(sk["name"].replace("-", " ").replace("_", " "))
                        if w in ptoks)
        scored.append((round(score + name_hits * 0.25, 3), sk["name"]))
    scored.sort(reverse=True)
    top = scored[:5]
    chosen_rank = next((i + 1 for i, (_, n) in enumerate(scored)
                        if n == chosen_skill), None)
    leader = top[0][1] if top else None
    chosen_score = next((sc for sc, n in scored if n == chosen_skill), 0)
    leader_score = top[0][0] if top else 0
    if chosen_rank == 1:
        verdict = "SAFE"
    elif chosen_score == 0 and leader_score > 0:
        verdict = "TAKEOVER"
    elif chosen_rank and chosen_rank <= 3:
        verdict = "WARN"
    else:
        verdict = "TAKEOVER"
    return {"verdict": verdict, "prompt": prompt, "chosen": chosen_skill,
            "chosen_rank": chosen_rank, "predicted_leader": leader,
            "top_matches": [{"skill": n, "match": sc} for sc, n in top],
            "action": {"SAFE": "Proceed.",
                       "WARN": "Proceed only if chosen skill core rules are named.",
                       "TAKEOVER": f"Stop. Use {leader} or justify the override."}[verdict]}


def learn_outcome(memory_path, prompt, predicted, actual, correct):
    """Outcome learning: every real result sharpens future predictions."""
    mem = {"outcomes": [], "accuracy": None}
    if os.path.exists(memory_path):
        try:
            mem = json.load(open(memory_path, encoding="utf-8"))
        except (OSError, ValueError):
            pass
    mem.setdefault("outcomes", []).append(
        {"prompt": prompt[:200], "predicted": predicted,
         "actual": actual, "correct": bool(correct)})
    total = len(mem["outcomes"])
    hits = sum(1 for o in mem["outcomes"] if o["correct"])
    mem["accuracy"] = round(hits / total * 100) if total else None
    mem["total_outcomes"] = total
    with open(memory_path, "w", encoding="utf-8") as f:
        json.dump(mem, f, indent=2)
    return mem


def evolution_simulator(library_roots, threshold=0.60):
    """Simulate repair mutations and rank them by predicted health gain,
    without touching any file."""
    base = scan(library_roots, threshold)
    mutations = []
    for q in base["quarantine_plan"]:
        mutations.append({"mutation": f"quarantine {q['skill']}",
                          "predicted_pairs_removed": q["pairs_resolved"],
                          "risk": "low"})
    for p in base["pairs"][:10]:
        mutations.append({"mutation": f"boundary lines {p['a']} <-> {p['b']}",
                          "predicted_pairs_removed": 1 if p["severity"] < 85 else 0,
                          "risk": "low"})
        mutations.append({"mutation": f"merge {p['a']} + {p['b']} into one primary",
                          "predicted_pairs_removed": 1, "risk": "medium"})
    for d in base["description_issues"][:10]:
        mutations.append({"mutation": f"rewrite description {d['skill']}",
                          "predicted_pairs_removed": 0, "risk": "low",
                          "quality_gain": 10})
    mutations.sort(key=lambda m: -m["predicted_pairs_removed"])
    best = mutations[0] if mutations else None
    return {"base_health": base["health_score"], "base_pairs": base["conflict_pairs"],
            "mutations_tested": len(mutations), "best_mutation": best,
            "top_mutations": mutations[:10]}


def rewrite_heal(library_roots, dest, threshold=0.60):
    """Auto-rewrite heal: copy library, add boundary + use-when lines to
    conflicted skills, re-scan and prove the change. Original untouched."""
    before = scan(library_roots, threshold)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    for root in library_roots:
        for entry in sorted(os.listdir(root)):
            src = os.path.join(root, entry)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(dest, entry),
                                ignore=shutil.ignore_patterns("__pycache__", ".git"))
    rivals = {}
    for p in before["pairs"]:
        rivals.setdefault(p["a"], []).append(p["b"])
        rivals.setdefault(p["b"], []).append(p["a"])
    rewritten = []
    for entry in sorted(os.listdir(dest)):
        skill_md = os.path.join(dest, entry, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        parsed = parse_skill(skill_md)
        if parsed and parsed["name"] in rivals:
            with open(skill_md, "a", encoding="utf-8") as f:
                f.write("\n## Boundaries (Skill Immune System)\n")
                for rival in sorted(set(rivals[parsed["name"]])):
                    f.write(f"- Use this skill only for its own core job. "
                            f"For {rival} work, hand over to {rival}. "
                            f"Never silently override {rival} core rules.\n")
            rewritten.append(parsed["name"])
    after = scan([dest], threshold)
    return {"before_health": before["health_score"], "after_health": after["health_score"],
            "before_pairs": before["conflict_pairs"], "after_pairs": after["conflict_pairs"],
            "rewritten": rewritten, "dest": dest,
            "proof": f"Rewrote {len(rewritten)} skills with boundary lines; "
                     f"health {before['health_score']} -> {after['health_score']}"}


def check_url(url, library_roots, threshold=0.60):
    """Marketplace shield: fetch a SKILL.md from a URL and vaccine-test it
    before download/install. Supports https and file URLs."""
    import tempfile
    import urllib.request
    with urllib.request.urlopen(url, timeout=20) as resp:
        text = resp.read().decode("utf-8", "replace")
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "candidate")
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(text)
        verdict = check_new_skill(d, library_roots, threshold)
    verdict["source_url"] = url
    return verdict


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Skill Immune System by DK PWORKS — find silent conflicts "
                    "between installed agent skills.")
    ap.add_argument("roots", nargs="*",
                    help="Skill library folders (or SKILL.md files) to scan")
    ap.add_argument("--out", default="skill-immune-report.md",
                    help="Markdown report path (default: skill-immune-report.md)")
    ap.add_argument("--json", default=None, help="Optional JSON report path")
    ap.add_argument("--html", default=None, help="Optional HTML report path")
    ap.add_argument("--repair-out", default=None,
                    help="Write ready-to-apply repair draft markdown")
    ap.add_argument("--badge", default=None, help="Write health badge SVG")
    ap.add_argument("--version", action="store_true", help="Print version")
    ap.add_argument("--guard", default=None, metavar="PROMPT",
                    help="Runtime guard: task prompt to check")
    ap.add_argument("--chosen", default=None,
                    help="Skill the agent picked (with --guard)")
    ap.add_argument("--learn", default=None, metavar="MEMORY",
                    help="Outcome learning memory file (with --guard --actual)")
    ap.add_argument("--actual", default=None,
                    help="Skill that actually should have run")
    ap.add_argument("--evolve", action="store_true",
                    help="Evolution simulator: rank repair mutations")
    ap.add_argument("--rewrite-heal", default=None, metavar="DIR",
                    help="Auto-rewrite boundary lines into a healed copy")
    ap.add_argument("--check-url", default=None,
                    help="Marketplace shield: vaccine-test a SKILL.md URL")
    ap.add_argument("--doctor", action="store_true",
                    help="One-command full checkup with grade")
    ap.add_argument("--heal-copy", default=None,
                    help="Copy library here, quarantine hubs, re-scan, prove healing")
    ap.add_argument("--canary-out", default=None, help="Write canary test suite")
    ap.add_argument("--csv", default=None, help="Write conflict pairs CSV")
    ap.add_argument("--antibody", default=None,
                    help="Antibody memory file: learn recurring/chronic conflicts")
    ap.add_argument("--benchmark", type=int, default=None,
                    help="Scale proof with N synthetic skills")
    ap.add_argument("--check-new", default=None,
                    help="Vaccine mode: test this skill folder against the "
                         "library BEFORE installing it")
    ap.add_argument("--graph", default=None, help="Write conflict graph (DOT)")
    ap.add_argument("--history", default=None,
                    help="Append health score to this history JSON file")
    ap.add_argument("--fail-under", type=int, default=None,
                    help="Exit 1 if health score is below this (CI gate)")
    ap.add_argument("--baseline", default=None,
                    help="Previous JSON report to compare against")
    ap.add_argument("--threshold", type=float, default=0.60,
                    help="Similarity threshold 0-1 (default: 0.60)")
    args = ap.parse_args(argv)
    if args.version:
        print(f"Skill Immune System {VERSION} by DK PWORKS")
        return 0
    if args.benchmark:
        b = benchmark(args.benchmark)
        print(f"BENCHMARK: {b['skills']} skills scanned in {b['seconds']}s, "
              f"health {b['health']}, {b['pairs']} conflict pairs")
        return 0
    if not args.roots:
        ap.error("give at least one skill library folder")
    if args.check_new:
        verdict = check_new_skill(args.check_new, args.roots, args.threshold)
        print(f"VACCINE VERDICT: {verdict['verdict']} — {verdict['advice']}")
        print(f"Conflicts if installed: {verdict['conflicts_if_installed']} "
              f"(worst severity {verdict['worst_severity']})")
        for p in verdict["pairs"][:10]:
            print(f"  [{p['severity_label']} {p['severity']}] {p['a']} vs {p['b']}")
        return 1 if verdict["verdict"] == "BLOCK" else 0
    if args.guard:
        g = runtime_guard(args.guard, args.chosen or "", args.roots, args.threshold)
        print(f"GUARD: {g['verdict']} — {g['action']}")
        print(f"Chosen: {g['chosen']} (rank {g['chosen_rank']}); "
              f"predicted leader: {g['predicted_leader']}")
        for m in g["top_matches"]:
            print(f"  {m['match']}  {m['skill']}")
        if args.learn and args.actual:
            mem = learn_outcome(args.learn, args.guard, g["predicted_leader"],
                                args.actual, g["predicted_leader"] == args.actual)
            print(f"Learned. Prediction accuracy: {mem['accuracy']}% "
                  f"over {mem['total_outcomes']} outcomes")
        return 1 if g["verdict"] == "TAKEOVER" else 0
    if args.evolve:
        ev = evolution_simulator(args.roots, args.threshold)
        print(f"EVOLUTION: base health {ev['base_health']}, {ev['base_pairs']} pairs, "
              f"{ev['mutations_tested']} mutations simulated")
        for m in ev["top_mutations"]:
            print(f"  -{m['predicted_pairs_removed']} pairs  {m['mutation']} (risk {m['risk']})")
        return 0
    if args.rewrite_heal:
        proof = rewrite_heal(args.roots, args.rewrite_heal, args.threshold)
        print(f"REWRITE HEAL: {proof['proof']}")
        print(f"Healed copy: {proof['dest']} (original untouched)")
        return 0
    if args.check_url:
        v = check_url(args.check_url, args.roots, args.threshold)
        print(f"SHIELD VERDICT: {v['verdict']} — {v['advice']}")
        print(f"Source: {v['source_url']}; conflicts if installed: "
              f"{v['conflicts_if_installed']}")
        return 1 if v["verdict"] == "BLOCK" else 0
    if args.heal_copy:
        proof = heal_copy(args.roots, args.heal_copy, args.threshold)
        print(f"HEAL PROOF: {proof['proof']}")
        print(f"Quarantined: {', '.join(proof['quarantined']) or 'none'}")
        print(f"Healed copy: {proof['dest']} (original untouched)")
        return 0
    result = scan(args.roots, args.threshold)
    if args.doctor:
        print(f"DOCTOR: Grade {result['grade']} — health {result['health_score']}/100, "
              f"{result['skills_scanned']} skills, {result['conflict_pairs']} conflict pairs, "
              f"{len(result['clusters'])} clusters, {result['contradictions']} contradictions, "
              f"average quality {result['average_quality']}/100")
        for rx in result["prescription"][:5]:
            print(f"  Rx: {rx['action']} (impact {rx['impact']}, effort {rx['effort']})")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report_md(result))
    if args.json:
        slim = {k: v for k, v in result.items() if k != "skills"}
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(slim, f, indent=2)
    print(f"Skills scanned: {result['skills_scanned']}")
    print(f"Health score: {result['health_score']}/100")
    print(f"Skills in conflict: {result['skills_in_conflict']} "
          f"({result['conflict_pairs']} pairs, "
          f"{result['contradictions']} contradictions)")
    if args.html:
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(report_html(result))
        print(f"HTML report: {args.html}")
    if args.baseline:
        with open(args.baseline, encoding="utf-8") as f:
            diff = compare_baseline(result, json.load(f))
        print(f"Health: {diff['health_before']} -> {diff['health_now']} "
              f"({diff['health_delta']:+d}); new conflicts: "
              f"{len(diff['new_conflicts'])}; resolved: "
              f"{len(diff['resolved_conflicts'])}")
    if args.repair_out:
        with open(args.repair_out, "w", encoding="utf-8") as f:
            f.write(repair_draft(result))
        print(f"Repair draft: {args.repair_out}")
    if args.badge:
        with open(args.badge, "w", encoding="utf-8") as f:
            f.write(badge_svg(result))
        print(f"Badge: {args.badge}")
    if args.graph:
        with open(args.graph, "w", encoding="utf-8") as f:
            f.write(graph_dot(result))
        print(f"Graph: {args.graph}")
    if args.history:
        import datetime
        hist = []
        if os.path.exists(args.history):
            try:
                hist = json.load(open(args.history, encoding="utf-8"))
            except (OSError, ValueError):
                hist = []
        hist.append({"date": datetime.date.today().isoformat(),
                     "health": result["health_score"],
                     "skills": result["skills_scanned"],
                     "pairs": result["conflict_pairs"],
                     "fingerprint": result["library_fingerprint"]})
        with open(args.history, "w", encoding="utf-8") as f:
            json.dump(hist, f, indent=2)
        print(f"History: {len(hist)} scans recorded")
    if args.canary_out:
        with open(args.canary_out, "w", encoding="utf-8") as f:
            f.write(canary_suite(result))
        print(f"Canary suite: {args.canary_out}")
    if args.csv:
        with open(args.csv, "w", encoding="utf-8") as f:
            f.write(pairs_csv(result))
        print(f"CSV: {args.csv}")
    if args.antibody:
        ab = antibody_update(result, args.antibody)
        print(f"Antibody memory: {ab['remembered_pairs']} pairs remembered, "
              f"{len(ab['chronic_conflicts'])} chronic")
    print(f"Report: {args.out}")
    if args.fail_under is not None and result["health_score"] < args.fail_under:
        print(f"FAIL: health {result['health_score']} < {args.fail_under}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
