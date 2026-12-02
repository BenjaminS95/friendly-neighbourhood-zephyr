#!/usr/bin/env python3
"""Print a Markdown summary of a pytest JUnit XML report."""
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
rows, props = [], []
for case in root.iter("testcase"):
    name = case.get("name")
    if case.find("failure") is not None or case.find("error") is not None:
        status = "FAIL"
    elif case.find("skipped") is not None:
        status = "SKIP"
    else:
        status = "PASS"
    rows.append((name, status, float(case.get("time", 0))))
    for p in case.iter("property"):
        props.append((name, p.get("name"), p.get("value")))

passed = sum(1 for _, s, _ in rows if s == "PASS")
print(f"### HIL test results: {passed}/{len(rows)} passed\n")
print("| Test | Result | Time (s) |\n|---|---|---|")
for n, s, t in rows:
    print(f"| {n} | {s} | {t:.2f} |")
if props:
    print("\n### Measurements\n")
    print("| Test | Metric | Value |\n|---|---|---|")
    for n, k, v in props:
        print(f"| {n} | {k} | {v} |")
