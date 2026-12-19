'''Budget math for Grant Forge: classification, totals, caps and unit economics.'''

from .parser import to_amount

CATEGORIES = (
    ('Personnel', ('salar', 'wage', 'staff', 'personnel', 'fte', 'coordinator', 'director',
                  'founder', 'payroll', 'coach', 'teacher', 'mentor', 'counsel')),
    ('Fringe benefits', ('fringe', 'benefit', 'payroll tax', 'workers comp')),
    ('Travel', ('travel', 'mileage', 'lodging', 'hotel', 'airfare', 'transport', 'gasoline',
                'registration fee', 'conference')),
    ('Equipment', ('equipment', 'laptop', 'computer', 'vehicle', 'furniture', 'tool', 'device',
                   'hardware', 'software license')),
    ('Materials and supplies', ('material', 'suppl', 'consumable', 'kit', 'book', 'toolkit')),
    ('Program activities', ('program', 'activit', 'event', 'workshop', 'training', 'field trip',
                             'session', 'club', 'curriculum', 'summer')),
    ('Participant support', ('participant', 'stipend', 'childcare', 'meal', 'snack', 'bus',
                              'uniform', 'scholarship', 'child care')),
    ('Evaluation and data', ('evaluation', 'assess', 'survey', 'data', 'analysis', 'research')),
    ('Administration and overhead', ('admin', 'overhead', 'utilit', 'rent', 'audit', 'accounting',
                                     'bookkeep', 'marketing', 'website', 'insurance', 'board',
                                     'communication')),
)

INDIRECT_HINTS = ('indirect', 'f&a', 'overhead', 'facilities and administrative')


def classify(label):
    '''Bucket a budget line into a cost category.'''
    low = label.lower()
    for name, keys in CATEGORIES:
        for key in keys:
            if key in low:
                return name
    return 'Other direct costs'


def analyze_budget(brief, facts):
    '''Turn the budget section into totals, caps and unit economics.'''
    lines = []
    direct = 0.0
    explicit_indirect = 0.0
    for row in brief.budget_lines():
        label = row['label']
        low = label.lower()
        if any(hint in low for hint in INDIRECT_HINTS):
            category = 'Indirect costs'
            explicit_indirect += row['amount']
        else:
            category = classify(label)
            direct += row['amount']
        lines.append({'label': label, 'amount': row['amount'], 'category': category})

    total_lines = direct + explicit_indirect
    rate = facts.get('indirect_rate')
    cap_pct = facts.get('indirect_cap')
    if cap_pct is None:
        cap_pct = 15.0

    if explicit_indirect > 0:
        indirect = explicit_indirect
        indirect_source = 'explicit line in the budget'
    elif rate:
        indirect = direct * rate / 100.0
        indirect_source = 'stated rate of ' + format(rate, '.2g') + '% applied to direct costs'
    else:
        indirect = 0.0
        indirect_source = 'no rate found'

    cap_amount = direct * cap_pct / 100.0
    over_cap = indirect > cap_amount + 0.5
    allowed_indirect = min(indirect, cap_amount)
    total_request = direct + allowed_indirect

    requested = facts.get('amount')
    gap = None
    gap_pct = None
    if requested:
        gap = total_request - requested
        gap_pct = abs(gap) / requested

    units = facts.get('target_units') or 0
    cost_per_unit = None
    if units and units > 0 and total_request > 0:
        cost_per_unit = total_request / units

    largest_share = 0.0
    if total_lines > 0:
        largest_share = max([line['amount'] for line in lines] or [0.0]) / total_lines

    org_budget = facts.get('org_budget')
    org_share = None
    if org_budget and total_request > 0:
        org_share = total_request / org_budget

    match = facts.get('match_amount') or 0.0
    match_ratio = None
    if match > 0 and total_request > 0:
        match_ratio = match / total_request

    category_totals = {}
    for line in lines:
        category_totals[line['category']] = round(category_totals.get(line['category'], 0.0) + line['amount'], 2)

    notes = []
    if not lines:
        notes.append('No budget lines were found in the brief.')
    if rate is None and explicit_indirect <= 0:
        notes.append('No indirect rate was found.')
    if over_cap:
        notes.append('Indirect costs exceed the ' + format(cap_pct, '.2g') + '% cap by ' +
                     format(indirect - cap_amount, ',.0f') + '.')
    if gap is not None and gap_pct is not None and gap_pct > 0.05:
        notes.append('The budget adds up to ' + format(total_request, ',.0f') + ' but the request says ' +
                     format(requested, ',.0f') + '.')

    return {
        'lines': lines,
        'direct_total': round(direct, 2),
        'indirect_amount': round(allowed_indirect, 2),
        'indirect_uncapped': round(indirect, 2),
        'indirect_rate': rate,
        'indirect_cap_pct': cap_pct,
        'indirect_source': indirect_source,
        'over_cap': over_cap,
        'total_request': round(total_request, 2),
        'requested_amount': requested,
        'gap': None if gap is None else round(gap, 2),
        'gap_pct': None if gap_pct is None else round(gap_pct, 4),
        'target_units': units,
        'cost_per_unit': None if cost_per_unit is None else round(cost_per_unit, 2),
        'largest_line_share': round(largest_share, 4),
        'org_budget': org_budget,
        'org_share': None if org_share is None else round(org_share, 4),
        'match_amount': match,
        'match_ratio': None if match_ratio is None else round(match_ratio, 4),
        'category_totals': category_totals,
        'notes': notes,
    }

