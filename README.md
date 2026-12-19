# Grant Forge

A local-first grant application readiness workbench for nonprofits.
Paste a grant brief, get a scored review of whether the application is ready to submit,
a real budget with cap and unit-cost math, a workback timeline, an attachments checklist,
and a first draft narrative with the gaps marked.

Everything runs on your machine. No API keys, no network calls, no LLM. The brief never leaves the app.

## Why this exists

Most grant applications fail for boring reasons: the budget does not add up to the amount requested,
the indirect rate is over the funder cap, the outcome section has no numbers in it, the narrative is
one page of jargon, or the team submits on the deadline day. None of that needs an LLM to catch.
It needs a checklist, some arithmetic, and someone who knows how a reviewer reads.

Grant Forge turns a rough brief into an ordered list of things to fix, each with the evidence that
triggered it, a concrete fix, and a fallback for when you cannot do the fix.

## What it does

- **Five axis readiness score (0-100):** Program fit, Budget credibility, Narrative quality,
  Eligibility and compliance, Track record and evidence. Each axis shows the checks that passed and failed.
- **Evidence-backed findings.** Every finding carries the exact line from the brief that triggered it,
  why it matters to a reviewer, a specific fix, and a fallback position if the fix is impossible.
- **Structural caps.** Some gaps make a perfect brief impossible: no amount requested caps the budget
  axis at 20 and the whole score at 45, a deadline in the past caps compliance at 10, missing registration
  caps compliance at 25. A brief cannot score well by hiding its holes.
- **Real budget math.** Line classification, direct and indirect split, funder cap check, cost per
  participant, largest line share, grant as a share of your operating budget, and the gap between what
  the budget adds up to and what you are asking for.
- **Narrative forensics.** Word count, Flesch-Kincaid grade, average sentence length, jargon density with
  the actual terms, sentences that open with an intention instead of an action, and claims about impact
  that carry no evidence.
- **Workback timeline.** Nine milestones measured backwards from the real deadline, with the dates they
  land on and what happens at each one.
- **Attachments and registrations checklist.** Seventeen items with a requirement level and an owner,
  plus conditional rows for large requests, participant counts and staffing.
- **Narrative outline and first draft.** A seven section plan with word budgets, then a draft assembled
  from the brief with bracketed placeholders wherever a piece is still missing.
- **Exports.** Markdown report, JSON report, budget CSV.
- **Run log.** Every analyzed brief can be saved in SQLite with a 1-5 rating so you can compare
  applications over time.
- **CLI and REST API.** The same engine runs from the command line or over HTTP.

## Quick start

    python3 -m pip install -r requirements.txt
    python3 app.py

Then open http://127.0.0.1:5000 and press Load sample.

## The brief format

Plain text. Sections in square brackets, fields as Key: value, budget lines as Label 12000.

    [Organization]
    Name: Riverbend Youth Collective
    Type: 501(c)(3) public charity
    Founded: 2014
    Staff: 6
    Annual budget: 850000
    UEI: K9J2PL7HQ1
    Indirect rate: 12%

    [Program]
    Name: After-School STEM Lab
    Need: the problem, with numbers
    Target: 120 students in grades 6-8
    Objectives: each goal as a number with a date

    [Funding]
    Funder: Lakeside Community Foundation
    Grant program: Youth STEM Access Initiative
    Amount: 75000
    Deadline: 2027-03-15
    Portal: online application, 12 pages of narrative

    [Prior funding]
    Current funders: City Education Fund 40000

    [Outcomes]
    Last year: 210 students served, 78 percent completed

    [Budget]
    Salaries 42000
    Fringe 9000
    Materials and supplies 6000

    [Narrative]
    Your narrative paragraph here.

Everything is optional. The more you fill in, the more the tool can check, and the more honestly it
can tell you what is still missing.

## CLI

    python3 app.py --brief samples/sample_brief.txt --stdout
    python3 app.py --brief samples/sample_brief.txt --md report.md --json report.json --csv budget.csv

## API

    GET  /api/health
    GET  /api/sample
    POST /api/analyze        {"brief": "..."}
    GET  /api/runs
    POST /api/runs            {"report": {...}, "rating": 4, "notes": "..."}
    POST /api/runs/<id>       {"rating": 5}
    DELETE /api/runs/<id>
    POST /api/export          {"report": {...}, "format": "md"}

## Tests

    python3 -m unittest discover -s tests

32 tests covering the parser, the budget math, the narrative analysis, the scoring engine, the
structural caps, all three exports and every API route.

## Layout

    app.py                  Flask app, REST API, CLI
    grant_forge/parser.py   brief parsing: sections, fields, budget lines
    grant_forge/budget.py   line classification, totals, caps, unit economics
    grant_forge/narrative.py readability, jargon, evidence, outcomes
    grant_forge/engine.py   the five axes, findings, caps, timeline, checklist, draft
    grant_forge/report.py   Markdown, JSON and CSV builders
    grant_forge/db.py       SQLite run log
    templates/ static/      vanilla JS dark UI, no build step, no dependencies
    samples/ tests/

## Design notes

- Standard library engine. No third party packages outside Flask for the web layer.
- No network calls, no API keys, no telemetry. The brief is analyzed in process.
- SQLite file lives in data/ and is gitignored. Override with GRANT_FORGE_DB.
- The engine is deterministic: same brief in, same report out.

