'''Report builders for Grant Forge: Markdown, JSON and budget CSV.'''

import json


def to_markdown(report):
    '''Render the full report as Markdown.'''
    lines = []
    facts = report.get('facts', {})
    lines.append('# Grant Forge report')
    lines.append('')
    lines.append('**Score ' + str(report.get('score', 0)) + '/100 - ' + report.get('verdict', '') + '**')
    lines.append('')
    lines.append(report.get('verdict_note', ''))
    lines.append('')
    lines.append('Generated ' + report.get('generated_at', '') + '.')
    lines.append('')
    lines.append('## Scorecard')
    lines.append('')
    lines.append('| Axis | Score | Weight | Points |')
    lines.append('| --- | --- | --- | --- |')
    for axis in report.get('axes', []):
        lines.append('| ' + axis['name'] + ' | ' + str(axis['score']) + ' | ' + str(axis['weight']) + '% | ' +
                     str(axis['earned_points']) + '/' + str(axis['possible_points']) + ' |')
    lines.append('')
    caps = report.get('caps', [])
    if caps:
        lines.append('Structural caps applied:')
        for cap in caps:
            lines.append('- ' + cap['axis'] + ' capped at ' + str(cap['cap']) + ' - ' + cap['reason'])
        lines.append('')
    lines.append('## Findings')
    lines.append('')
    findings = report.get('findings', [])
    if not findings:
        lines.append('No findings. The brief holds up.')
        lines.append('')
    for item in findings:
        lines.append('### ' + item['id'] + ' [' + item['severity'].upper() + '] ' + item['title'])
        lines.append('')
        lines.append('- **Axis:** ' + item['axis'])
        lines.append('- **Evidence:** ' + item['evidence'])
        lines.append('- **Why it matters:** ' + item['why'])
        lines.append('- **Fix:** ' + item['fix'])
        lines.append('- **If you cannot:** ' + item['fallback'])
        lines.append('')
    strengths = report.get('strengths', [])
    if strengths:
        lines.append('## What already works')
        lines.append('')
        for row in strengths:
            lines.append('- ' + row['title'] + ' (' + row['axis'] + ')')
        lines.append('')
    budget = report.get('budget', {})
    lines.append('## Budget')
    lines.append('')
    lines.append('| Line | Amount | Category |')
    lines.append('| --- | --- | --- |')
    for line in budget.get('lines', []):
        lines.append('| ' + line['label'] + ' | ' + format(line['amount'], ',.0f') + ' | ' + line['category'] + ' |')
    lines.append('')
    lines.append('- Direct costs: ' + format(budget.get('direct_total', 0), ',.0f'))
    lines.append('- Indirect costs: ' + format(budget.get('indirect_amount', 0), ',.0f') + ' (' +
                 str(budget.get('indirect_source', '')) + ')')
    lines.append('- Total request: ' + format(budget.get('total_request', 0), ',.0f'))
    if budget.get('cost_per_unit'):
        lines.append('- Cost per participant: ' + format(budget['cost_per_unit'], ',.2f'))
    for note in budget.get('notes', []):
        lines.append('- Note: ' + note)
    lines.append('')
    narrative = report.get('narrative', {})
    lines.append('## Narrative')
    lines.append('')
    lines.append('- Words: ' + str(narrative.get('word_count', 0)) + ', sentences: ' +
                 str(narrative.get('sentence_count', 0)))
    lines.append('- Readability: ' + narrative.get('readability_band', '') + ' (grade ' +
                 str(narrative.get('flesch_kincaid')) + ')')
    lines.append('- Average sentence length: ' + str(narrative.get('avg_sentence_words', 0)) + ' words')
    lines.append('- Jargon density: ' + str(narrative.get('jargon_per_100', 0)) + ' per 100 words')
    uncited = narrative.get('uncited_claims', [])
    if uncited:
        lines.append('- Claims without evidence:')
        for row in uncited:
            lines.append('  - ' + row['sentence'])
    lines.append('')
    timeline = report.get('timeline', {})
    lines.append('## Timeline')
    lines.append('')
    lines.append(timeline.get('note', ''))
    lines.append('')
    if timeline.get('items'):
        lines.append('| Date | Milestone |')
        lines.append('| --- | --- |')
        for row in timeline['items']:
            lines.append('| ' + row['date'] + ' | ' + row['name'] + ' - ' + row['detail'] + ' |')
        lines.append('')
    lines.append('## Attachments and registrations')
    lines.append('')
    lines.append('| Item | Requirement | Owner |')
    lines.append('| --- | --- | --- |')
    for row in report.get('checklist', []):
        lines.append('| ' + row['name'] + ' | ' + row['requirement'] + ' | ' + row['owner'] + ' |')
    lines.append('')
    lines.append('## Narrative outline')
    lines.append('')
    for row in report.get('outline', []):
        lines.append('- **' + row['section'] + '** (' + str(row['word_budget']) + ' words): ' + row['prompt'])
    lines.append('')
    lines.append('## Draft narrative')
    lines.append('')
    lines.append(report.get('draft', ''))
    lines.append('')
    return '\n'.join(lines)


def to_json(report):
    return json.dumps(report, indent=2, default=str)


def budget_csv(report):
    '''Budget lines plus a summary block as CSV.'''
    budget = report.get('budget', {})
    rows = ['Line,Amount,Category,Share']
    total = budget.get('total_request', 0) or 0
    for line in budget.get('lines', []):
        share = format(line['amount'] / total, '.4f') if total else '0.0000'
        label = line['label'].replace('"', '""')
        rows.append('"' + label + '",' + format(line['amount'], '.2f') + ',"' + line['category'] + '",' + share)
    rows.append('')
    rows.append('Summary,Amount')
    rows.append('Direct costs,' + format(budget.get('direct_total', 0), '.2f'))
    rows.append('Indirect costs,' + format(budget.get('indirect_amount', 0), '.2f'))
    rows.append('Total request,' + format(budget.get('total_request', 0), '.2f'))
    if budget.get('cost_per_unit') is not None:
        rows.append('Cost per participant,' + format(budget['cost_per_unit'], '.2f'))
    return '\n'.join(rows) + '\n'

