#!/usr/bin/env python3
"""Checks that the skill's files agree with each other. Standard library only.

Run from the repository root:  python tools/check.py

It reads files and runs the two contrast scripts; it changes nothing. Exit code 1
when a check fails. What it checks:

 1. SKILL.md has a name and a description within the 1024-character limit.
 2. Every .md path a skill file names in backticks exists.
 3. Every source key cited in brackets has a row in references/sources.md.
 4. The rule index (references/rules.md) and the section files list the same rules,
    with the same titles and severities; every "rule N.N" mentioned exists.
 5. references/data/wcag-criteria.md holds exactly the 31 Level A and 24 Level AA
    criteria of WCAG 2.2, and each Rule line points at an existing rule.
 6. Each plugin command in commands/ has its file in skills/guidance/commands/.
 7. The luminance table is the one tools/make_luminance_table.py generates.
 8. scripts/contrast.py gives known ratios, and contrast.mjs prints the same lines
    (skipped when Node is not installed).
 9. Each eval case has a prompt and at least one grader.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "guidance")
failures = []


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def rel(path):
    return os.path.relpath(path, SKILL).replace("\\", "/")


def fail(message):
    failures.append(message)


def order(number):
    return tuple(int(part) for part in number.split("."))


skill_files = []
for folder, _, names in os.walk(SKILL):
    for file_name in names:
        if file_name.endswith(".md"):
            skill_files.append(os.path.join(folder, file_name))
skill_files.sort()

# 1. frontmatter
skill_md = read(os.path.join(SKILL, "SKILL.md"))
front = re.match(r"---\n(.*?)\n---\n", skill_md, re.S)
if not front:
    fail("SKILL.md: no frontmatter")
else:
    name = re.search(r"^name: (.*)$", front.group(1), re.M)
    description = re.search(r"^description: (.*)$", front.group(1), re.M)
    if not name or name.group(1).strip() != "guidance":
        fail("SKILL.md: name is not 'guidance'")
    if not description:
        fail("SKILL.md: no description")
    else:
        text = description.group(1)
        if len(text) > 1024:
            fail("SKILL.md: description is %d characters, over 1024" % len(text))
        if ": " in text or " #" in text:
            fail("SKILL.md: unquoted description holds ': ' or ' #', which YAML reads as structure")
if skill_md.count("\n") > 500:
    fail("SKILL.md: over 500 lines")

# 2. paths named in backticks
SEARCH = ["", "references", "references/rules", "references/formats", "references/data",
          "references/data/colour", "references/data/scales"]
for path in skill_files:
    for ref in set(re.findall(r"`([^`\s]*?\.md)`", read(path))):
        if "<" in ref or "*" in ref or os.path.basename(ref) in ("design-decisions.md", "DESIGN.md", "PRODUCT.md"):
            continue
        places = [os.path.join(os.path.dirname(path), ref)] + [os.path.join(SKILL, s, ref) for s in SEARCH]
        if not any(os.path.exists(p) for p in places):
            fail("%s: names a file that does not exist: %s" % (rel(path), ref))
for script in re.findall(r"`(scripts/[\w.-]+)`", "".join(read(p) for p in skill_files)):
    if not os.path.exists(os.path.join(SKILL, script)):
        fail("a skill file names a script that does not exist: %s" % script)

# 3. source keys
sources = read(os.path.join(SKILL, "references", "sources.md"))
defined = set(re.findall(r"^\| ([A-Z0-9][A-Z0-9.-]*) \|", sources, re.M))
for path in skill_files:
    if path.endswith("sources.md"):
        continue
    for bracket in re.findall(r"\[([^\[\]]+)\]", read(path)):
        for key in re.findall(r"\b([A-Z][A-Z0-9]*(?:-[A-Z0-9.]+)+)\b", bracket):
            if key in defined or key == "S-AAA":
                continue
            if re.fullmatch(r"WCAG-\d+\.\d+\.\d+", key):
                continue  # criteria without a row: sources.md, Notes
            fail("%s: source key with no row in sources.md: %s" % (rel(path), key))

# 4. rules: index against section files
sections = {}
for path in skill_files:
    if "/rules/" in path.replace("\\", "/"):
        for number, title, severity in re.findall(r"^\*\*(\d+\.\d+) (.+?)\*\* \((.+?)\) \[", read(path), re.M):
            sections[number] = (title, severity)
index_text = read(os.path.join(SKILL, "references", "rules.md"))
index = {}
for line in index_text.split("## Rules by section", 1)[1].strip().splitlines():
    for item in re.sub(r"^\d+\. ", "", line).split(" · "):
        match = re.match(r"(\d+\.\d+) (.+?) \((.+)\)$", item.strip())
        if match:
            index[match.group(1)] = (match.group(2), match.group(3))
        else:
            fail("rules.md: cannot read index item: %s" % item[:60])
for number in sorted(set(index) ^ set(sections), key=order):
    fail("rule %s is in the index or in a section file, not both" % number)
for number in sorted(set(index) & set(sections), key=order):
    if index[number] != sections[number]:
        fail("rule %s: the index says '%s (%s)', its file says '%s (%s)'"
             % ((number,) + index[number] + sections[number]))
for path in skill_files:
    text = read(path)
    for group in re.findall(r"\b[Rr]ules? ((?:\d+\.\d+(?:, | and | or | to )?)+)", text):
        for number in re.findall(r"\d+\.\d+", group):
            if number not in sections:
                fail("%s: mentions rule %s, which does not exist" % (rel(path), number))
    if path.endswith("checklist.md"):
        for number in re.findall(r"[(;,] ?(\d+\.\d+)(?=[,;)])", text):
            if number not in sections:
                fail("checklist.md: names rule %s, which does not exist" % number)

# 5. WCAG criteria
LEVEL_A = ("1.1.1 1.2.1 1.2.2 1.2.3 1.3.1 1.3.2 1.3.3 1.4.1 1.4.2 2.1.1 2.1.2 2.1.4 2.2.1 2.2.2 2.3.1 "
           "2.4.1 2.4.2 2.4.3 2.4.4 2.5.1 2.5.2 2.5.3 2.5.4 3.1.1 3.2.1 3.2.2 3.2.6 3.3.1 3.3.2 3.3.7 4.1.2").split()
LEVEL_AA = ("1.2.4 1.2.5 1.3.4 1.3.5 1.4.3 1.4.4 1.4.5 1.4.10 1.4.11 1.4.12 1.4.13 2.4.5 2.4.6 2.4.7 "
            "2.4.11 2.5.7 2.5.8 3.1.2 3.2.3 3.2.4 3.3.3 3.3.4 3.3.8 4.1.3").split()
criteria_text = read(os.path.join(SKILL, "references", "data", "wcag-criteria.md"))
found = dict(re.findall(r"^### (\d+\.\d+\.\d+) .+? \((A|AA)\)", criteria_text, re.M))
for number, level in [(n, "A") for n in LEVEL_A] + [(n, "AA") for n in LEVEL_AA]:
    if found.get(number) != level:
        fail("wcag-criteria.md: %s should be Level %s, found %s" % (number, level, found.get(number)))
for number in found:
    if number not in LEVEL_A and number not in LEVEL_AA:
        fail("wcag-criteria.md: %s is not a Level A or AA criterion of WCAG 2.2" % number)
for number, body in re.findall(r"^### (\d+\.\d+\.\d+).*?\n(.*?)(?=^### |\Z)", criteria_text, re.M | re.S):
    for rule_line in re.findall(r"^- Rule: (.*)$", body, re.M):
        for rule in re.findall(r"(?<![\d.])(\d+\.\d+)(?![\d.]*\d)", rule_line):
            if rule not in sections:
                fail("wcag-criteria.md: %s points at rule %s, which does not exist" % (number, rule))

# 6. plugin commands
for stub in sorted(os.listdir(os.path.join(ROOT, "commands"))):
    if not os.path.exists(os.path.join(SKILL, "commands", stub)):
        fail("commands/%s has no skills/guidance/commands/%s" % (stub, stub))
try:
    json.loads(read(os.path.join(ROOT, ".claude-plugin", "plugin.json")))
    json.loads(read(os.path.join(ROOT, ".claude-plugin", "marketplace.json")))
except ValueError as err:
    fail(".claude-plugin: invalid JSON: %s" % err)

# 7. luminance table
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_luminance_table  # noqa: E402

table_path = os.path.join(ROOT, make_luminance_table.OUT)
if not os.path.exists(table_path) or read(table_path) != make_luminance_table.table():
    fail("luminance-table.md is not what tools/make_luminance_table.py generates: run it")

# 8. contrast scripts
VECTORS = [
    ("999999/ffffff", "2.84:1", "FAIL"),
    ("777777/ffffff", "4.47:1", "FAIL (close)"),
    ("767676/ffffff", "4.54:1", "pass (close)"),
    ("000000/ffffff", "21.00:1", "pass"),
    ("ffffff/ffffff", "1.00:1", "FAIL"),
    ("d9d9d9/ffffff=3", "1.41:1", "FAIL"),
    ("6e7781/ffffff=3", "4.54:1", "pass"),
    ("rgba(0,0,0,.6)/#fff", "5.74:1", "pass"),
    ("rgb(0 0 0 / 60%)/fff", "5.74:1", "pass"),
    ("0009/fff", "5.74:1", "pass"),
    ("#fff/#0b57d0", "6.38:1", "pass"),
]
arguments = [vector[0] for vector in VECTORS]
python_script = os.path.join(SKILL, "scripts", "contrast.py")
node_script = os.path.join(SKILL, "scripts", "contrast.mjs")


def run(command):
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode != 0:
        fail("%s exited with %d: %s" % (os.path.basename(command[1]), done.returncode, done.stderr.strip()))
    return done.stdout.splitlines()


python_lines = run([sys.executable, python_script] + arguments)
for (argument, ratio, verdict), line in zip(VECTORS, python_lines):
    if ("  %s  " % ratio) not in line or not line.endswith("  " + verdict):
        fail("contrast.py %s: expected %s %s, got: %s" % (argument, ratio, verdict, line))
if len(python_lines) != len(VECTORS):
    fail("contrast.py printed %d lines for %d pairs" % (len(python_lines), len(VECTORS)))
node = shutil.which("node")
if node:
    if run([node, node_script] + arguments) != python_lines:
        fail("contrast.mjs and contrast.py print different lines for the same pairs")
    if run([node, node_script, "--lum", "0b57d0"]) != run([sys.executable, python_script, "--lum", "0b57d0"]):
        fail("contrast.mjs and contrast.py print different luminances")
else:
    print("note: Node not found, contrast.mjs not compared")

# 9. evals
evals = os.path.join(ROOT, "evals")
cases = 0
for case in sorted(os.listdir(evals)):
    folder = os.path.join(evals, case)
    if not os.path.isdir(folder) or case == "results":
        continue
    cases += 1
    if not os.path.exists(os.path.join(folder, "prompt.md")):
        fail("evals/%s: no prompt.md" % case)
    graders = os.path.join(folder, "graders")
    if not os.path.isdir(graders) or not [g for g in os.listdir(graders) if g.endswith(".md")]:
        fail("evals/%s: no grader" % case)

if failures:
    print("%d problem(s):" % len(failures))
    for message in failures:
        print("  - " + message)
    sys.exit(1)
print("ok: %d skill files, %d rules, %d WCAG criteria, %d source keys, %d eval cases"
      % (len(skill_files), len(sections), len(found), len(defined), cases))
