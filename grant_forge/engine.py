'''Scoring engine for Grant Forge: five axes, evidence-backed findings, caps.'''

import re
from datetime import date, datetime, timedelta

from .budget import analyze_budget
from .narrative import analyze_narrative
from .parser import parse_brief, to_amount

WEIGHTS = (
    ('Program fit', 22),
    ('Budget credibility', 22),
    ('Narrative quality', 20),
    ('Eligibility and compliance', 18),
    ('Track record and evidence', 18),
)

SEVERITY_ORDER = {'critical': 0, 'major': 1, 'minor': 2}

STATUS_HINTS = ('501(c)(3)', '501c3', 'nonprofit', 'non-profit', 'charity', 'charitable', 'foundation',
                 'community', 'church', 'government', 'university', 'college', 'school district',
                 'public charity', 'c corporation', 'llc', 'association', 'society', 'trust')

REGISTRATION_HINTS = ('uei', 'sam.gov', 'sam ', 'ein', 'tax id', 'registration', 'registered',
                       'charity number', 'charity no', 'registration number')


def quote(text, limit=150):
    text = (text or '').strip()
    if len(text) <= limit:
        return text
    return text[:limit] + '...'


def money(raw):
    if raw is None:
        return None
    return to_amount(raw)


def percent(raw):
    if raw is None:
        return None
    text = str(raw).strip()
    value = to_amount(text.replace('%', ''))
    if value is None:
        return None
    if '%' in text:
        return value
    if 0 < value <= 1:
        return round(value * 100.0, 2)
    return value


def parse_date(raw):
    if not raw:
        return None
    text = str(raw).strip()
    formats = ('%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y', '%B %d, %Y', '%b %d, %Y', '%d %B %Y',
               '%B %d %Y', '%d %b %Y')
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def first_number(text):
    if text is None:
        return None
    match = re.search(r'[\d][\d,]*', str(text))
    if not match:
        return None
    try:
        return float(match.group(0).replace(',', ''))
    except ValueError:
        return None


def tokens(text):
    stop = {'program', 'grant', 'funding', 'fund', 'funds', 'with', 'that', 'this', 'from',
            'their', 'will', 'have', 'been', 'your', 'organization', 'nonprofit', 'project',
            'awards', 'application', 'community', 'support', 'services', 'service'}
    found = set(re.findall(r'[a-z]{4,}', (text or '').lower()))
    return found - stop


def extract_facts(brief):
    '''Pull every fact the engine needs out of the brief.'''
    facts = {}
    facts['org_name'] = (brief.get_in('organization', 'name', 'org name', 'organization name', 'applicant') or
                            brief.get_any('org name', 'organization name', 'applicant', 'name'))
    facts['org_type'] = brief.get_any('type', 'org type', 'legal status', 'entity type', 'status')
    facts['founded'] = brief.get_any('founded', 'year founded', 'established', 'since', 'year formed')
    facts['staff'] = brief.get_any('staff', 'staff size', 'fte', 'employees', 'team', 'staff count')
    facts['org_budget'] = money(brief.get_any('annual budget', 'org budget', 'organization budget',
                                                'operating budget', 'current budget'))
    facts['program'] = (brief.get_in('program', 'name', 'program name', 'project name', 'initiative') or
                            brief.get_any('program', 'program name', 'project name', 'initiative'))
    facts['need'] = brief.get_any('need', 'problem', 'need statement', 'rationale', 'why now')
    facts['target'] = brief.get_any('target', 'target population', 'beneficiaries', 'participants',
                                    'students served', 'people served', 'served', 'clients')
    facts['funder'] = brief.get_any('funder', 'funder name', 'foundation', 'grantmaker', 'sponsor',
                                    'opportunity', 'funding opportunity')
    facts['fund_program'] = brief.get_any('grant program', 'program name offered', 'funding opportunity',
                                          'opportunity name', 'call for proposals', 'rfp', 'rfa')
    facts['amount'] = money(brief.get_any('amount requested', 'grant amount', 'amount', 'request',
                                           'total request', 'asking for', 'award amount'))
    facts['deadline_raw'] = brief.get_any('deadline', 'due date', 'due', 'submission deadline', 'closes',
                                           'deadline date', 'apply by')
    facts['deadline'] = parse_date(facts['deadline_raw'])
    facts['prior_funding'] = brief.get_any('prior funding', 'previous grants', 'funding history',
                                            'prior awards', 'current funders', 'other funders')
    facts['outcomes_data'] = brief.get_any('outcomes', 'impact', 'results', 'last year', 'people served',
                                            'performance', 'success rate')
    facts['letters'] = brief.get_any('letters of support', 'support letters', 'partners', 'partnerships',
                                      'endorsements', 'collaborators')
    facts['objectives'] = brief.get_any('objectives', 'goals', 'expected outcomes', 'outcomes', 'targets')
    facts['registration'] = brief.get_any('uei', 'uei number', 'sam', 'ein', 'tax id', 'registration',
                                           'charity number', 'registration number')
    facts['indirect_rate'] = percent(brief.get_any('indirect rate', 'f&a rate', 'indirect', 'overhead rate',
                                                    'indirect cost rate'))
    facts['indirect_cap'] = percent(brief.get_any('indirect cap', 'max indirect', 'cap', 'f&a cap',
                                                   'maximum indirect'))
    facts['match_amount'] = money(brief.get_any('match', 'matching funds', 'cost share', 'match amount'))
    facts['rate_note'] = brief.get_any('rate agreement', 'negotiated rate', 'de minimis', 'rate basis',
                                        'agreement')
    facts['portal'] = brief.get_any('portal', 'application form', 'submit', 'submission method', 'rfa',
                                     'rfp', 'no lo', 'online application')
    facts['narrative'] = brief.narrative_text()
    target_number = first_number(facts['target'])
    facts['target_units'] = int(target_number) if target_number else 0
    staff_number = first_number(facts['staff'])
    facts['staff_count'] = int(staff_number) if staff_number else 0
    founded_year = first_number(facts['founded'])
    facts['founded_year'] = int(founded_year) if founded_year else 0
    low = brief.text.lower()
    facts['status_hint'] = any(hint in facts['org_type'].lower() for hint in STATUS_HINTS)
    facts['registration_hint'] = any(hint in low for hint in REGISTRATION_HINTS)
    return facts


class Ledger:
    '''Collects scored checks, findings and strengths.'''

    def __init__(self):
        self.checks = []
        self.findings = []
        self.strengths = []

    def check(self, axis, points, passed, title, evidence='', why='', fix='', fallback='',
              severity='minor', note=''):
        self.checks.append({
            'axis': axis, 'title': title, 'points': points, 'passed': bool(passed),
            'evidence': evidence, 'note': note,
        })
        if passed:
            self.strengths.append({'axis': axis, 'title': title, 'note': note})
        else:
            self.findings.append({
                'id': 'F' + str(len(self.findings) + 1),
                'axis': axis,
                'severity': severity,
                'title': title,
                'evidence': evidence,
                'why': why,
                'fix': fix,
                'fallback': fallback,
            })
        return bool(passed)


def check_fit(ledger, facts, budget, narrative, brief, today):
    axis = 'Program fit'
    need = facts['need']
    ledger.check(axis, 25, len(need) >= 60,
                 'The need statement says what the problem is',
                 quote(need) if need else 'No need statement found in the brief.',
                 'Reviewers score need first. Without a specific problem the rest of the narrative has nothing to sit on.',
                 'Write three or four sentences: who is affected, how many, what it costs them today, and why it matters now.',
                 'If you lack local data, use the closest published number and cite it explicitly.',
                 severity='major')
    target = facts['target']
    has_count = bool(target) and first_number(target) is not None
    ledger.check(axis, 20, has_count,
                 'The population served is named with a number',
                 quote(target) if target else 'No target population found.',
                 'A funder cannot size your impact without knowing how many people the money reaches.',
                 'State the population with a count: 120 students in grades 6-8 at three north-corridor schools.',
                 'If the count is not final, give a range and explain the enrollment process that settles it.',
                 severity='major')
    described = bool(facts['program']) and (bool(facts['objectives']) or narrative['word_count'] >= 80)
    ledger.check(axis, 20, described,
                 'The program itself is described, not just named',
                 quote(facts['program']) if facts['program'] else 'No program description found.',
                 'A name plus a need is half an application. Reviewers need to see what the money actually buys.',
                 'Describe the activities: who does what, how often, with what staff, over what period.',
                 'If the program is new, describe the design and name who validated it.',
                 severity='major')
    measurable = narrative['measurable'] or bool(re.search(r'\d', facts['objectives'] or ''))
    ledger.check(axis, 20, measurable,
                 'Outcomes are measurable numbers, not intentions',
                 ('Narrative numbers found: ' + str(narrative['numbers_found'])) if narrative['has_text']
                 else 'No narrative supplied.',
                 'Vague goals read as vague management. Numbers are what a funder scores.',
                 'Turn every goal into a number with a date: raise attendance from 62 percent to 80 percent by June 2027.',
                 'If the baseline is unknown, say what you will measure in the first quarter and report it back.',
                 severity='major')
    aligned = False
    if facts['fund_program'] and (facts['program'] or facts['need']):
        overlap = tokens(facts['fund_program']) & tokens(facts['program'] + ' ' + facts['need'] + ' ' +
                                                       facts['objectives'])
        aligned = bool(overlap)
    elif facts['funder'] and (facts['program'] or facts['need']):
        aligned = True
    ledger.check(axis, 15, aligned,
                 'The work lines up with what the funder asked for',
                 quote(facts['fund_program'] or facts['funder']) if (facts['fund_program'] or facts['funder'])
                 else 'No funder or opportunity named.',
                 'Reviewers fund what they said they would fund. You have to quote their language back to them.',
                 'Re-read the call for proposals and mirror its exact words in your first paragraph and your title.',
                 'If the fit is partial, say which piece you meet exactly and which you stretch.',
                 severity='major')


def check_budget(ledger, facts, budget, narrative, brief, today):
    axis = 'Budget credibility'
    amount = facts['amount']
    ledger.check(axis, 20, bool(amount and amount > 0),
                 'The amount requested is stated',
                 ('Requested: ' + format(amount, ',.0f')) if amount else 'No amount requested found.',
                 'An application without a number is not an application.',
                 'State the total you are asking for, and whether it is one year or multi-year.',
                 'If you are unsure, request the smallest amount that runs the core program for one year.',
                 severity='major')
    lines = budget['lines']
    ledger.check(axis, 20, len(lines) >= 3 and budget['direct_total'] > 0,
                 'The budget is broken into lines',
                 (str(len(lines)) + ' budget lines, direct total ' + format(budget['direct_total'], ',.0f'))
                 if lines else 'No budget lines found in the brief.',
                 'A single lump sum invites the reviewer to guess, and guessers say no.',
                 'Break the request into at least four named lines with one real number each.',
                 'If the budget is a quote from a partner, show their quote and the date of the quote.',
                 severity='major')
    indirect_ok = (budget['indirect_amount'] > 0) and (not budget['over_cap'])
    ledger.check(axis, 20, indirect_ok,
                 'Indirect costs are present and inside the funder cap',
                 budget['indirect_source'] + ' (cap ' + format(budget['indirect_cap_pct'], '.2g') + '%)',
                 'Many funders cap overhead. Over the cap you lose money on the request you thought you had.',
                 'Add your indirect rate as its own line and check it against the cap in the guidelines.',
                 'If the cap is below your rate, request the capped amount and cover the difference from other funds.',
                 severity='major')
    cpu = budget['cost_per_unit']
    plausible = cpu is not None and 25 <= cpu <= 10000
    ledger.check(axis, 15, plausible,
                 'Cost per participant is stated and looks reasonable',
                 (format(cpu, ',.2f') + ' per participant') if cpu else 'No participant count found.',
                 'Cost per unit is the number a reviewer checks first. It has to survive the question.',
                 'Divide the total request by the number of people served and check it against similar programs.',
                 'If the unit is high, show what one participant actually receives: sessions, hours, materials.',
                 severity='minor')
    share = budget['largest_line_share']
    dominant_ok = share <= 0.6
    ledger.check(axis, 15, dominant_ok,
                 'No single line swallows the budget',
                 ('Largest line is ' + format(share * 100, '.1f') + ' percent of the budget'),
                 'A budget that is one big line reads as a guess, or as one unfunded promise.',
                 'Break the dominant line into its parts, or explain in the justification why it is one cost.',
                 'If it is a real one-off, move it to year two or reduce the request to fit.',
                 severity='minor')
    gap_pct = budget['gap_pct']
    ledger.check(axis, 10, gap_pct is None or gap_pct <= 0.05,
                 'The budget adds up to the amount requested',
                 ('Budget total ' + format(budget['total_request'], ',.0f') + ' vs request ' +
                  format(facts['amount'] or 0, ',.0f')) if facts['amount'] else 'No request to compare against.',
                 'A mismatch between the summary and the table is the fastest way to lose trust in the whole budget.',
                 'Reconcile the two numbers and make one the source of truth.',
                 'If the request is rounded, say that it is rounded and why.',
                 severity='minor')


def check_narrative(ledger, facts, budget, narrative, brief, today):
    axis = 'Narrative quality'
    words = narrative['word_count']
    length_ok = 250 <= words <= 1500
    ledger.check(axis, 20, length_ok,
                 'The narrative is long enough to argue and short enough to read',
                 str(words) + ' words' + ('' if narrative['has_text'] else ' (no narrative supplied)'),
                 'Most funders expect a few hundred words per section. Too short reads thin, too long gets cut.',
                 'Aim for the section limits in the guidelines. Write to the need, not to the page.',
                 'If you are over the limit, cut background and keep problem, action and numbers.',
                 severity='major')
    density = narrative['jargon_per_100']
    ledger.check(axis, 20, density <= 3.0,
                 'The narrative avoids grant jargon',
                 (format(density, '.1f') + ' jargon terms per 100 words: ' +
                  ', '.join(row['term'] for row in narrative['jargon'][:5])) if narrative['jargon']
                 else 'No jargon detected.',
                 'Jargon is a signal that the writer has not decided what the sentence means yet.',
                 'Replace each jargon term with the plain word: leverage becomes use, stakeholders become people.',
                 'If the term is the funder language, keep it once in the first paragraph and use plain words after.',
                 severity='minor')
    grade = narrative['flesch_kincaid']
    ledger.check(axis, 15, grade is not None and grade <= 12,
                 'A reviewer can read it without a dictionary',
                 narrative['readability_band'],
                 'Reviewers read hundreds of these. Dense prose reads as evasive, even when the work is good.',
                 'Shorten sentences to about 18 words and cut clauses until each sentence makes one point.',
                 'Keep technical terms only where the funder expects them, and define them once.',
                 severity='minor')
    uncited = narrative['uncited_claims']
    ledger.check(axis, 20, not uncited,
                 'Every claim about impact has evidence behind it',
                 ('; '.join(row['sentence'] for row in uncited[:3])) if uncited else 'No uncited claims found.',
                 'An unsupported claim is the first thing a skeptical reviewer tests.',
                 'Attach a number, a date and a source to each claim, or take the claim out.',
                 'If you genuinely have no data, describe what you will measure instead of asserting impact.',
                 severity='major')
    avg = narrative['avg_sentence_words']
    ledger.check(axis, 15, avg <= 24,
                 'Sentences stay short enough to follow',
                 ('Average sentence length ' + str(avg) + ' words'),
                 'Long sentences hide the point. The number usually comes at the end of a sentence nobody finishes.',
                 'Split any sentence over 25 words in half.',
                 'Keep the long sentence only for the one idea that genuinely needs it.',
                 severity='minor')
    weak = narrative['weak_openers']
    ledger.check(axis, 10, not weak,
                 'Sentences start with actions, not with intentions',
                 ('; '.join(row['opener'] for row in weak[:3])) if weak else 'No weak openers found.',
                 'A goal that begins will be is a promise, not a plan.',
                 'Rewrite them in the present tense as what the program does: the lab opens weekly, the mentor meets.',
                 'If the work has not started, write it as a funded plan with a start date.',
                 severity='minor')

def check_compliance(ledger, facts, budget, narrative, brief, today):
    axis = 'Eligibility and compliance'
    deadline = facts['deadline']
    if deadline is None:
        deadline_ok = False
        evidence = 'No deadline found in the brief.'
        severity = 'major'
        fix = 'Add the exact submission date and time, with the timezone if the portal uses one.'
    elif deadline < today:
        deadline_ok = False
        evidence = 'Deadline ' + deadline.isoformat() + ' is ' + str((today - deadline).days) + ' days in the past.'
        severity = 'critical'
        fix = 'Move to the next open cycle and set the new deadline before you start rewriting.'
    else:
        deadline_ok = True
        evidence = 'Deadline ' + deadline.isoformat() + ', ' + str((deadline - today).days) + ' days from today.'
        severity = 'major'
        fix = 'Add the exact submission date and time, with the timezone if the portal uses one.'
    ledger.check(axis, 25, deadline_ok,
                 'The deadline is real and still ahead of you',
                 evidence,
                 'Everything else in this report is noise if the application arrives after the portal closes.',
                 fix,
                 'If the date passed, find the next cycle and treat this as a template for it.',
                 severity=severity)
    status_ok = bool(facts['org_type']) and facts['status_hint']
    ledger.check(axis, 20, status_ok,
                 'Your legal status is stated',
                 quote(facts['org_type']) if facts['org_type'] else 'No legal status found.',
                 'Eligibility is the first filter. An unrecognized status reads as a risk.',
                 'State your legal form exactly as your registration says: 501(c)(3) public charity, or 501(c)(3) private operating foundation.',
                 'If you are a fiscal sponsor, name the sponsor and note you are applying under their eligibility.',
                 severity='major')
    registration_ok = bool(facts['registration']) or facts['registration_hint']
    ledger.check(axis, 15, registration_ok,
                 'Registration identifiers are in the brief',
                 quote(facts['registration']) if facts['registration'] else 'No UEI, EIN or registration number found.',
                 'Identifiers missing from the brief are usually missing from the application too.',
                 'Add your UEI, EIN and charity registration number, and confirm SAM.gov is active.',
                 'If registration is in progress, note the date you applied and keep the confirmation email.',
                 severity='minor')
    rate_ok = bool(facts['rate_note'])
    ledger.check(axis, 10, rate_ok,
                 'The indirect rate has a stated basis',
                 quote(facts['rate_note']) if facts['rate_note'] else 'No note on how the rate was set.',
                 'A rate with no basis is the first number a reviewer questions.',
                 'Say whether it is a negotiated rate, de minimis, or what you are requesting and why.',
                 'If you have no agreement, request the standard rate and accept a lower award if needed.',
                 severity='minor')
    funder_ok = bool(facts['funder'])
    ledger.check(axis, 10, funder_ok,
                 'The funder is named',
                 quote(facts['funder']) if facts['funder'] else 'No funder named.',
                 'Every rule changes with the funder. Without a name there is nothing to check against.',
                 'Name the funder and the exact program or call for proposals.',
                 'If you are shopping one brief to several funders, split it into one brief per funder.',
                 severity='minor')
    portal_ok = bool(facts['portal'])
    ledger.check(axis, 20, portal_ok,
                 'The submission route and format are known',
                 quote(facts['portal']) if facts['portal'] else 'No portal, form or submission method found.',
                 'Page limits, attachments and forms differ. Getting this wrong loses a complete application.',
                 'Note the portal, the character or page limits, the file formats and how many references it wants.',
                 'If the guidelines are unclear, email the program officer and keep the reply.',
                 severity='major')


def check_track(ledger, facts, budget, narrative, brief, today):
    axis = 'Track record and evidence'
    prior = facts['prior_funding']
    ledger.check(axis, 20, bool(prior),
                 'Your funding history is written down',
                 quote(prior) if prior else 'No prior funders or awards mentioned.',
                 'A first-time applicant carries more risk, so the history you do have needs to be visible.',
                 'List your current and past funders with amounts and years, and note anything that ended.',
                 'If you are new, name your fiscal sponsor, your partners and the staff experience you do have.',
                 severity='major')
    outcomes = facts['outcomes_data']
    outcomes_ok = bool(outcomes) and first_number(outcomes) is not None
    ledger.check(axis, 25, outcomes_ok,
                 'Last year outcomes are quantified',
                 quote(outcomes) if outcomes else 'No outcome numbers found.',
                 'Past performance is the strongest argument you can make for future funding.',
                 'Give one number per outcome: people served, completion rate, change in the measure, cost per outcome.',
                 'If you have no results yet, give the earliest evidence you do have and label it honestly.',
                 severity='major')
    founded = facts['founded_year']
    years = (today.year - founded) if founded else 0
    ledger.check(axis, 15, bool(founded) and years >= 3,
                 'Your organization has a track record',
                 (str(founded) + ', about ' + str(years) + ' years') if founded else 'No founding year found.',
                 'Funders price risk. A new organization needs a stronger track record, not a stronger story.',
                 'State the founding year and what you have delivered since.',
                 'If you are young, lean on named staff experience and partner delivery history.',
                 severity='minor')
    staff_ok = facts['staff_count'] > 0
    ledger.check(axis, 20, staff_ok,
                 'Staffing capacity is stated',
                 (str(facts['staff_count']) + ' staff or FTE') if facts['staff_count'] else 'No staffing numbers found.',
                 'A request larger than the team reads as a plan that will not be delivered.',
                 'State your team size and which roles the grant pays for, including the fraction of each.',
                 'If you will hire with this grant, say so, and name the role and the start date.',
                 severity='minor')
    partners = facts['letters']
    ledger.check(axis, 20, bool(partners),
                 'Partners or letters of support are identified',
                 quote(partners) if partners else 'No partners or support letters mentioned.',
                 'Third-party support is the cheapest credibility you can buy.',
                 'Name each partner, what they will contribute, and whether their letter is already written.',
                 'If you have no formal partners, name the schools, clinics or agencies you work with.',
                 severity='minor')

MILESTONES = (
    (-21, 'Program narrative first draft', 'Outcomes and need only. No polish yet.'),
    (-16, 'Budget locked', 'Line items, indirect rate and the funder cap reconciled.'),
    (-12, 'Support letters requested', 'Partners need two weeks to return something usable.'),
    (-9, 'Attachments collected', 'Form 990, financials, IRS letter, board roster, staff bios.'),
    (-6, 'Internal red-team review', 'Someone who has not read the draft reads it now.'),
    (-4, 'Narrative polish and proofread', 'Cut 15 percent, fix jargon, check every number.'),
    (-2, 'Submission draft complete', 'Everything in the portal, still not submitted.'),
    (-1, 'Submit early', 'Deadline-day traffic is real. Submit the day before.'),
    (0, 'Deadline', 'Timestamped receipt. Save it and write the confirmation down.'),
)

CHECKLIST = (
    ('IRS tax exemption letter', 'required', 'Finance lead', 'The letter must name your exact legal name.'),
    ('Most recent Form 990', 'required', 'Finance lead', 'Send the full filing, not just the cover page.'),
    ('Financial statements or audit', 'required', 'Finance lead', 'Most funders want the two most recent periods.'),
    ('Board roster with affiliations', 'required', 'Executive director', 'Every member, and the employer of each.'),
    ('Staff bios or resumes', 'required', 'Program lead', 'One page each, matched to the roles in the budget.'),
    ('UEI and SAM.gov registration', 'required', 'Finance lead', 'Must be active before the deadline, not on the day.'),
    ('Indirect cost rate agreement', 'if applicable', 'Finance lead', 'A signed agreement beats a self-negotiated rate.'),
    ('Organizational chart', 'if applicable', 'Program lead', 'One page is enough.'),
    ('Logic model or theory of change', 'if applicable', 'Program lead', 'Inputs to outputs to outcomes, on one page.'),
    ('Work plan with timeline', 'if applicable', 'Program lead', 'Quarterly, with an owner next to each task.'),
    ('Evaluation plan and instruments', 'if applicable', 'Evaluator', 'Name the tool and say when it runs.'),
    ('Letters of support or partner agreements', 'if applicable', 'Development lead', 'Collect them before you write about them.'),
    ('Budget justification narrative', 'required', 'Finance lead', 'Walk each line in the words of the program.'),
    ('Executive summary or abstract', 'required', 'Executive director', 'Often the first thing the reviewer reads.'),
    ('State or charity registration documents', 'if applicable', 'Executive director', 'Only if the opportunity asks.'),
    ('Proof of insurance', 'if applicable', 'Finance lead', 'Only if the opportunity asks.'),
    ('Conflict of interest disclosures', 'if applicable', 'Executive director', 'Disclose, do not hide.'),
)

OUTLINE = (
    ('Executive summary', 150, 'One paragraph a board member could read: problem, what you do, who you serve, what you want.'),
    ('Need statement', 300, 'The problem with numbers: who is affected, how many, what it costs them, and why now.'),
    ('Program description', 500, 'What happens in the program, step by step, with the staffing and the schedule.'),
    ('Goals and measurable outcomes', 400, 'Every goal as a number with a date. This is what reviewers score.'),
    ('Evaluation and learning', 250, 'How you know it worked: the instrument, the baseline, and when you measure.'),
    ('Sustainability', 200, 'What happens after this grant ends: other funders, revenue, or the cost of continuing.'),
    ('Budget justification', 300, 'Walk each line item in the words of the program, not the words of accounting.'),
)


def build_timeline(facts, today):
    deadline = facts['deadline']
    if not deadline:
        return {'deadline': None, 'days_left': None, 'items': [],
                'note': 'No deadline found, so no workback schedule can be built.'}
    days_left = (deadline - today).days
    items = []
    for offset, name, detail in MILESTONES:
        when = deadline + timedelta(days=offset)
        items.append({'date': when.isoformat(), 'offset_days': offset, 'name': name,
                      'detail': detail, 'past': when < today})
    if days_left < 0:
        note = 'The deadline has passed. Move to the next cycle and reuse this brief as the template.'
    elif days_left < 3:
        note = 'Under three days left. Submit what is complete rather than losing the cycle.'
    elif days_left < 10:
        note = 'Under ten days left. Cut scope to what you can finish well.'
    elif days_left < 21:
        note = 'A compressed schedule. Keep the milestones below and skip the polish passes.'
    else:
        note = 'There is room for a real review cycle. Do not leave the draft to the last week.'
    return {'deadline': deadline.isoformat(), 'days_left': days_left, 'items': items, 'note': note}


def build_checklist(facts):
    items = []
    for name, requirement, owner, note in CHECKLIST:
        items.append({'name': name, 'requirement': requirement, 'owner': owner, 'note': note})
    if (facts['amount'] or 0) > 100000:
        items.append({'name': 'Sub-award and documentation policy', 'requirement': 'if applicable',
                      'owner': 'Finance lead',
                      'note': 'Requests over 100k often trigger a policy and documentation review.'})
    if facts['target_units']:
        items.append({'name': 'Per-participant cost worksheet', 'requirement': 'recommended',
                      'owner': 'Program lead',
                      'note': str(facts['target_units']) + ' participants. Keep the unit cost math ready to paste.'})
    if facts['staff_count']:
        items.append({'name': 'Staff time allocation sheet', 'requirement': 'recommended',
                      'owner': 'Finance lead',
                      'note': str(facts['staff_count']) + ' staff. Show how each FTE maps to a budget line.'})
    return items


def build_outline(facts):
    return [{'section': name, 'word_budget': words, 'prompt': prompt} for name, words, prompt in OUTLINE]

def build_draft(facts, budget, narrative):
    '''A first-draft narrative assembled from the brief, with placeholders for gaps.'''
    missing = []

    def pick(value, placeholder, label):
        if value and str(value).strip():
            return str(value).strip()
        missing.append(label)
        return placeholder

    lines = []
    lines.append('# Program narrative (first draft)')
    lines.append('')
    lines.append('## ' + pick(facts['program'], '[Program name]', 'program name'))
    lines.append('')
    lines.append('### 1. Need')
    lines.append('')
    lines.append(pick(facts['need'],
                      '[Add: the specific problem, how many people are affected, what it costs them today, and the source of each number. One number plus its source beats three numbers.]',
                      'need statement'))
    lines.append('')
    lines.append('### 2. Program')
    lines.append('')
    lines.append(pick(facts['program'], '[Program name]', 'program name'))
    lines.append('')
    lines.append('[Add: what happens week by week, who delivers it, with what staff and what partners.]')
    lines.append('')
    lines.append('### 3. Goals and measurable outcomes')
    lines.append('')
    lines.append(pick(facts['objectives'],
                      '[Add: each goal as a number with a date, starting from a baseline you can defend.]',
                      'objectives'))
    lines.append('')
    lines.append('### 4. Who we serve')
    lines.append('')
    lines.append(pick(facts['target'], '[Add: the population and the count.]', 'target population'))
    lines.append('')
    lines.append('### 5. Evidence and track record')
    lines.append('')
    lines.append(pick(facts['outcomes_data'],
                      '[Add: last year outcomes with numbers, and the sources of those numbers.]',
                      'outcome data'))
    lines.append('')
    lines.append('### 6. Evaluation')
    lines.append('')
    lines.append('[Add: the evaluation method, the instrument, the baseline and when you report back.]')
    lines.append('')
    lines.append('### 7. Sustainability')
    lines.append('')
    lines.append('[Add: what continues after this grant ends, and what it will cost.]')
    lines.append('')
    lines.append('### 8. The ask')
    lines.append('')
    if facts['amount']:
        lines.append('We are asking ' + format(facts['amount'], ',.0f') + ' from ' +
                     (facts['funder'] or '[funder]') + ' to ' +
                     ('serve ' + str(facts['target_units']) + ' participants' if facts['target_units']
                      else '[number of participants]') + '.')
    else:
        lines.append('[Add: the amount you are asking for, the period it covers, and what it buys.]')
        missing.append('amount requested')
    lines.append('')
    lines.append('### 9. Budget justification')
    lines.append('')
    if budget['lines']:
        for line in budget['lines']:
            lines.append('- ' + line['label'] + ': ' + format(line['amount'], ',.0f') +
                         ' (' + line['category'] + ') - [why this amount is the right amount]')
    else:
        lines.append('[Add: a line-by-line justification of every budget line.]')
        missing.append('budget lines')
    lines.append('')
    lines.append('---')
    lines.append('')
    lines.append('Missing pieces: ' + (', '.join(missing) if missing else 'none'))
    return '\n'.join(lines)

def build_caps(facts, narrative, today):
    '''Structural caps: some gaps make a perfect brief impossible.'''
    caps = []
    if not (facts['amount'] and facts['amount'] > 0):
        caps.append({'axis': 'Budget credibility', 'cap': 20, 'overall_cap': 45,
                     'reason': 'No amount requested, so the budget cannot be scored.'})
    deadline = facts['deadline']
    if deadline is None:
        caps.append({'axis': 'Eligibility and compliance', 'cap': 15, 'overall_cap': 40,
                     'reason': 'No deadline found in the brief.'})
    elif deadline < today:
        caps.append({'axis': 'Eligibility and compliance', 'cap': 10, 'overall_cap': 35,
                     'reason': 'The deadline has passed.'})
    if not facts['registration'] and not facts['registration_hint']:
        caps.append({'axis': 'Eligibility and compliance', 'cap': 25, 'overall_cap': 50,
                     'reason': 'No registration identifier in the brief.'})
    if narrative['word_count'] < 150:
        caps.append({'axis': 'Narrative quality', 'cap': 30, 'overall_cap': 55,
                     'reason': 'Too little narrative to judge.'})
    if not facts['target_units']:
        caps.append({'axis': 'Program fit', 'cap': 45, 'overall_cap': 60,
                     'reason': 'No numeric target population.'})
    if not facts['status_hint']:
        caps.append({'axis': 'Eligibility and compliance', 'cap': 30, 'overall_cap': 55,
                     'reason': 'Legal status is not stated.'})
    return caps


def verdict_for(score):
    if score >= 85:
        return ('Ready to submit', 'The brief holds together. Spend the remaining time on evidence and proofreading.')
    if score >= 70:
        return ('Submit with fixes', 'The shape is right. Close the major findings and the rest follows.')
    if score >= 55:
        return ('Major gaps', 'Fix the critical and major findings before any of this reaches a reviewer.')
    return ('Not ready', 'The foundation is missing. Rebuild the brief from the facts you already have.')


def _jsonable_facts(facts):
    out = {}
    for key, value in facts.items():
        out[key] = value.isoformat() if isinstance(value, date) else value
    return out


def analyze(brief_text, today=None):
    '''Run the whole workbench over a brief and return the full report.'''
    today = today or date.today()
    brief = parse_brief(brief_text)
    facts = extract_facts(brief)
    budget = analyze_budget(brief, facts)
    narrative = analyze_narrative(facts['narrative'])
    ledger = Ledger()
    check_fit(ledger, facts, budget, narrative, brief, today)
    check_budget(ledger, facts, budget, narrative, brief, today)
    check_narrative(ledger, facts, budget, narrative, brief, today)
    check_compliance(ledger, facts, budget, narrative, brief, today)
    check_track(ledger, facts, budget, narrative, brief, today)
    axes = []
    for name, weight in WEIGHTS:
        rows = [row for row in ledger.checks if row['axis'] == name]
        earned = sum(row['points'] for row in rows if row['passed'])
        possible = sum(row['points'] for row in rows)
        score = round(100.0 * earned / possible) if possible else 0
        axes.append({'name': name, 'score': score, 'weight': weight, 'earned_points': earned,
                     'possible_points': possible, 'checks': rows, 'caps': []})
    caps = build_caps(facts, narrative, today)
    for cap in caps:
        for row in axes:
            if row['name'] != cap['axis']:
                continue
            if row['score'] > cap['cap']:
                row['score'] = cap['cap']
                row['caps'].append(cap['reason'])
    overall = round(sum(row['score'] * row['weight'] / 100.0 for row in axes))
    for cap in caps:
        if cap['overall_cap'] and overall > cap['overall_cap']:
            overall = cap['overall_cap']
    axis_order = {name: index for index, (name, _) in enumerate(WEIGHTS)}
    findings = sorted(ledger.findings,
                      key=lambda row: (SEVERITY_ORDER.get(row['severity'], 3),
                                       axis_order.get(row['axis'], 9), row['id']))
    verdict, verdict_note = verdict_for(overall)
    risks = [row for row in findings if row['severity'] in ('critical', 'major')][:3]
    return {
        'generated_at': datetime.now().isoformat(timespec='seconds'),
        'today': today.isoformat(),
        'score': overall,
        'verdict': verdict,
        'verdict_note': verdict_note,
        'axes': axes,
        'weights': {name: weight for name, weight in WEIGHTS},
        'findings': findings,
        'strengths': ledger.strengths,
        'top_risks': risks,
        'caps': caps,
        'budget': budget,
        'narrative': narrative,
        'timeline': build_timeline(facts, today),
        'checklist': build_checklist(facts),
        'outline': build_outline(facts),
        'draft': build_draft(facts, budget, narrative),
        'facts': _jsonable_facts(facts),
    }

