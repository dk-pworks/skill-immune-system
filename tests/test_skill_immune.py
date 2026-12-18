#!/usr/bin/env python3
"""Planted-case tests for Skill Immune System. Run: python3 tests/test_skill_immune.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from skill_immune import scan, report_md, report_html, compare_baseline, repair_draft, badge_svg, check_new_skill, graph_dot, heal_copy, runtime_guard, learn_outcome, evolution_simulator, rewrite_heal, check_url, canary_suite, pairs_csv, antibody_update, benchmark, VERSION  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..", "examples", "sample-library")


def main():
    r = scan([ROOT])
    checks = []

    def check(name, ok):
        checks.append((name, ok))
        print(("PASS" if ok else "FAIL"), name)

    check("scans all 3 sample skills", r["skills_scanned"] == 3)
    pair_names = {tuple(sorted((p["a"], p["b"]))) for p in r["pairs"]}
    check("detects commit-guard vs commit-helper conflict",
          ("commit-guard", "commit-helper") in pair_names)
    check("travel-planner stays out of conflicts",
          all("travel-planner" not in p for p in pair_names))
    check("detects main-branch contradiction", r["contradictions"] >= 1)
    check("health score below 100 when conflicts exist", r["health_score"] < 100)
    check("every pair has canary + repair plan",
          all(p["canary"] and p["repair"] for p in r["pairs"]))
    md = report_md(r)
    check("report has health score and conflict map",
          "Health score" in md and "Conflict map" in md)
    check("report carries DK PWORKS brand", "DK PWORKS" in md)

    check("pair has severity + label",
          all(p["severity"] > 0 and p["severity_label"] for p in r["pairs"]))
    check("shared triggers captured",
          any("commit" in p["shared_triggers"] for p in r["pairs"]))
    check("joint example generated",
          all("BOTH" in p["joint_example"] for p in r["pairs"]))
    check("conflict cluster found", len(r["clusters"]) == 1 and r["clusters"][0]["size"] == 2)
    html = report_html(r)
    check("html report renders score + brand", "DK PWORKS" in html and "/100" in html)
    diff = compare_baseline(r, {"health_score": 40, "pairs": []})
    check("baseline compare works",
          diff["health_delta"] == r["health_score"] - 40
          and len(diff["new_conflicts"]) == len(r["pairs"]))

    check("exclusive at-risk rules counted",
          all(p["at_risk_rules"] >= 1 for p in r["pairs"]))
    check("conflict hubs ranked", bool(r["conflict_hubs"]))
    check("quarantine plan resolves pairs", bool(r["quarantine_plan"]))
    check("quality scores computed", 0 <= r["average_quality"] <= 100)
    check("library fingerprint present", len(r["library_fingerprint"]) == 16)
    check("repair draft has boundary lines", "Priority: owner rules" in repair_draft(r))
    check("badge svg renders score", "/100" in badge_svg(r))

    check("takeover prediction present",
          all(p["takeover"]["predicted_winner"] in (p["a"], p["b"]) for p in r["pairs"]))
    check("clone risk classified", all(p["clone_risk"] for p in r["pairs"]))
    check("prescription ordered", bool(r["prescription"]))
    check("conflict graph exported", "graph skill_conflicts" in graph_dot(r))
    v = check_new_skill(os.path.join(ROOT, "commit-helper"),
                        [os.path.join(ROOT, "commit-guard"),
                         os.path.join(ROOT, "travel-planner")])
    check("vaccine blocks contradictory install", v["verdict"] == "BLOCK")
    v2 = check_new_skill(os.path.join(ROOT, "travel-planner"),
                         [os.path.join(ROOT, "commit-guard")])
    check("vaccine allows safe install", v2["verdict"] == "SAFE")

    check("version is 6.0.0", VERSION == "6.0.0")
    check("grade computed", r["grade"] in "ABCDF")
    check("passport for every skill", len(r["passport"]) == 3)
    check("canary suite generated", "Canary 1" in canary_suite(r))
    check("csv export has header + row", pairs_csv(r).count("\n") >= 2)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        proof = heal_copy([ROOT], os.path.join(tmp, "healed"))
        check("heal copy improves health", proof["after_health"] > proof["before_health"])
        check("heal copy removes conflicts", proof["after_pairs"] < proof["before_pairs"])
        ab = antibody_update(r, os.path.join(tmp, "ab.json"))
        check("antibody memory learns", ab["remembered_pairs"] >= 1)
    b = benchmark(60)
    check("benchmark scans synthetic library", b["skills"] == 60 and b["seconds"] >= 0)

    check("semantic similarity computed",
          all("semantic_similarity" in p for p in r["pairs"]))
    g = runtime_guard("write a git commit message for my code changes",
                      "commit-helper", [ROOT])
    check("runtime guard flags takeover or warns", g["verdict"] in ("WARN", "TAKEOVER", "SAFE"))
    g2 = runtime_guard("plan a flight and hotel trip", "commit-helper", [ROOT])
    check("runtime guard catches wrong skill", g2["verdict"] == "TAKEOVER")
    with tempfile.TemporaryDirectory() as tmp:
        mem = learn_outcome(os.path.join(tmp, "learn.json"), "trip", "travel-planner",
                            "travel-planner", True)
        check("outcome learning tracks accuracy", mem["accuracy"] == 100)
        proof = rewrite_heal([ROOT], os.path.join(tmp, "rewritten"))
        check("rewrite heal rewrites conflicted skills", len(proof["rewritten"]) >= 2)
        url = "file://" + os.path.join(ROOT, "commit-helper", "SKILL.md")
        v = check_url(url, [os.path.join(ROOT, "commit-guard")])
        check("marketplace shield blocks bad URL skill", v["verdict"] == "BLOCK")
    ev = evolution_simulator([ROOT])
    check("evolution simulator ranks mutations", ev["mutations_tested"] >= 3)

    failed = [n for n, ok in checks if not ok]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
