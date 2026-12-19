'''Tests for Grant Forge.'''

import os
import sys
import tempfile
import unittest
from datetime import date

os.environ['GRANT_FORGE_DB'] = os.path.join(tempfile.gettempdir(), 'grant_forge_test.db')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from grant_forge.budget import analyze_budget, classify
from grant_forge.engine import analyze, extract_facts, parse_date, percent
from grant_forge.narrative import analyze_narrative, count_syllables
from grant_forge.parser import parse_brief, to_amount
from grant_forge.report import budget_csv, to_json, to_markdown

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_PATH = os.path.join(HERE, 'samples', 'sample_brief.txt')


def sample_brief():
    with open(SAMPLE_PATH, 'r', encoding='utf-8') as handle:
        return handle.read()


class ParserTest(unittest.TestCase):
    def test_amount_parsing(self):
        self.assertEqual(to_amount('75000'), 75000.0)
        self.assertEqual(to_amount('75,000'), 75000.0)
        self.assertEqual(to_amount('$ 75 000'), 75000.0)
        self.assertEqual(to_amount('75k'), 75000.0)
        self.assertEqual(to_amount('2, 381'), 2381.0)
        self.assertIsNone(to_amount('many'))

    def test_sections_and_fields(self):
        brief = parse_brief('[Organization]\nName: Riverbend\nType: 501(c)(3)\n\n[Budget]\nSalaries 40000')
        self.assertIn('organization', brief.order)
        self.assertIn('budget', brief.order)
        self.assertEqual(brief.get('name'), 'Riverbend')
        self.assertEqual(brief.get_any('type', 'org type'), '501(c)(3)')

    def test_section_scoped_lookup(self):
        brief = parse_brief('[Organization]\nName: Riverbend\n\n[Program]\nName: STEM Lab')
        self.assertEqual(brief.get_in('organization', 'name'), 'Riverbend')
        self.assertEqual(brief.get_in('program', 'name'), 'STEM Lab')

    def test_budget_lines(self):
        brief = parse_brief('[Budget]\nSalaries 42000\nFringe: 9000\nMatch 20%')
        rows = brief.budget_lines()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['amount'], 42000.0)
        self.assertEqual(rows[1]['label'], 'Fringe')

    def test_narrative_extraction(self):
        brief = parse_brief('[Narrative]\nWe serve students every week.\nWe measure everything we do.')
        self.assertIn('serve students', brief.narrative_text())


class NarrativeTest(unittest.TestCase):
    def test_counts_and_jargon(self):
        result = analyze_narrative('We leverage best practices. We foster resilience. We empower students.')
        self.assertEqual(result['word_count'], 10)
        self.assertGreaterEqual(result['jargon_count'], 3)
        self.assertTrue(result['jargon_per_100'] > 3)

    def test_uncited_claim_detected(self):
        result = analyze_narrative('Research shows this works.')
        self.assertEqual(len(result['uncited_claims']), 1)
        self.assertIn('Research shows', result['uncited_claims'][0]['sentence'])

    def test_claim_with_number_is_cited(self):
        result = analyze_narrative('Research shows 78 percent of students completed the session.')
        self.assertEqual(result['uncited_claims'], [])

    def test_weak_opener(self):
        result = analyze_narrative('We will be expanding the program.')
        self.assertEqual(len(result['weak_openers']), 1)

    def test_measurable_flag(self):
        result = analyze_narrative('We will serve 120 students and improve attendance to 80 percent.')
        self.assertTrue(result['measurable'])

    def test_syllable_counter(self):
        self.assertGreaterEqual(count_syllables('implementation'), 3)
        self.assertGreaterEqual(count_syllables('a'), 1)


class BudgetTest(unittest.TestCase):
    def brief(self):
        return parse_brief('[Budget]\nSalaries 42000\nFringe 9000\nMaterials 6000\nIndirect 8400')

    def test_classification(self):
        self.assertEqual(classify('Staff salaries'), 'Personnel')
        self.assertEqual(classify('Materials and supplies'), 'Materials and supplies')
        self.assertEqual(classify('Participant stipends'), 'Participant support')

    def test_totals_and_cost_per_unit(self):
        brief = self.brief()
        facts = extract_facts(brief)
        facts['target_units'] = 120
        result = analyze_budget(brief, facts)
        self.assertEqual(result['direct_total'], 57000.0)
        self.assertEqual(result['total_request'], 65400.0)
        self.assertAlmostEqual(result['cost_per_unit'], 545.0, places=2)

    def test_indirect_cap(self):
        brief = parse_brief('[Budget]\nSalaries 40000\nIndirect 12000')
        facts = extract_facts(brief)
        result = analyze_budget(brief, facts)
        self.assertTrue(result['over_cap'])
        self.assertEqual(result['indirect_amount'], 6000.0)


class EngineTest(unittest.TestCase):
    def test_strong_brief_scores_high(self):
        report = analyze(sample_brief())
        self.assertGreaterEqual(report['score'], 85)
        self.assertEqual(report['verdict'], 'Ready to submit')
        self.assertEqual(len(report['axes']), 5)

    def test_findings_carry_evidence_and_fixes(self):
        report = analyze('[Organization]\nName: Tiny Org')
        self.assertTrue(report['findings'])
        for item in report['findings']:
            self.assertTrue(item['evidence'])
            self.assertTrue(item['fix'])
            self.assertTrue(item['fallback'])
            self.assertIn(item['severity'], ('critical', 'major', 'minor'))
        order = {'critical': 0, 'major': 1, 'minor': 2}
        severities = [item['severity'] for item in report['findings']]
        self.assertEqual(severities, sorted(severities, key=lambda value: order[value]))

    def test_missing_amount_caps_the_budget_axis(self):
        report = analyze('[Organization]\nName: Tiny Org\nType: 501(c)(3)\n\n[Budget]\nSalaries 1000')
        budget_axis = [axis for axis in report['axes'] if axis['name'] == 'Budget credibility'][0]
        self.assertLessEqual(budget_axis['score'], 20)
        self.assertLessEqual(report['score'], 45)

    def test_past_deadline_caps_compliance(self):
        report = analyze('[Organization]\nName: Tiny Org\nType: 501(c)(3)\n\n[Funding]\nDeadline: 2020-01-01')
        compliance = [axis for axis in report['axes'] if axis['name'] == 'Eligibility and compliance'][0]
        self.assertLessEqual(compliance['score'], 10)
        self.assertLessEqual(report['score'], 35)

    def test_empty_brief_is_not_ready(self):
        report = analyze('')
        self.assertLess(report['score'], 55)
        self.assertEqual(report['verdict'], 'Not ready')
        self.assertTrue(report['caps'])

    def test_timeline_is_built_from_the_deadline(self):
        report = analyze(sample_brief())
        self.assertEqual(len(report['timeline']['items']), 9)
        self.assertEqual(report['timeline']['items'][-1]['name'], 'Deadline')

    def test_checklist_and_outline(self):
        report = analyze(sample_brief())
        self.assertGreater(len(report['checklist']), 10)
        self.assertEqual(len(report['outline']), 7)
        self.assertTrue(report['outline'][0]['word_budget'] > 0)

    def test_draft_lists_missing_pieces(self):
        report = analyze('[Organization]\nName: Tiny Org')
        self.assertIn('Missing pieces:', report['draft'])

    def test_date_and_percent_parsing(self):
        self.assertEqual(parse_date('2027-03-15'), date(2027, 3, 15))
        self.assertEqual(parse_date('03/15/2027'), date(2027, 3, 15))
        self.assertIsNone(parse_date('soon'))
        self.assertEqual(percent('12%'), 12.0)
        self.assertEqual(percent('0.12'), 12.0)


class ReportTest(unittest.TestCase):
    def test_markdown_contains_score_and_findings(self):
        report = analyze(sample_brief())
        text = to_markdown(report)
        self.assertIn('Scorecard', text)
        self.assertIn('Findings', text)
        self.assertIn('Budget justification', text)
        self.assertIn(str(report['score']), text)

    def test_json_round_trip(self):
        import json
        report = analyze(sample_brief())
        parsed = json.loads(to_json(report))
        self.assertEqual(parsed['score'], report['score'])

    def test_csv_lists_budget_lines(self):
        report = analyze(sample_brief())
        text = budget_csv(report)
        self.assertIn('Salaries', text)
        self.assertIn('Total request', text)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app
        cls.client = app.app.test_client()

    def test_health(self):
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()['ok'])

    def test_analyze(self):
        response = self.client.post('/api/analyze', json={'brief': sample_brief()})
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.get_json()['score'], 85)

    def test_empty_brief_rejected(self):
        response = self.client.post('/api/analyze', json={'brief': '   '})
        self.assertEqual(response.status_code, 400)

    def test_sample_endpoint(self):
        response = self.client.get('/api/sample')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Riverbend', response.get_json()['brief'])

    def test_run_log_round_trip(self):
        report = analyze(sample_brief())
        saved = self.client.post('/api/runs', json={'report': report, 'rating': 4})
        self.assertEqual(saved.status_code, 200)
        run_id = saved.get_json()['run_id']
        listed = self.client.get('/api/runs').get_json()['runs']
        self.assertTrue(any(row['id'] == run_id for row in listed))
        self.assertEqual(self.client.delete('/api/runs/' + str(run_id)).status_code, 200)

    def test_export_formats(self):
        report = analyze(sample_brief())
        for fmt, marker in (('md', 'Scorecard'), ('json', '"score"'), ('csv', 'Total request')):
            response = self.client.post('/api/export', json={'report': report, 'format': fmt})
            self.assertEqual(response.status_code, 200)
            self.assertIn(marker, response.data.decode('utf-8'))


if __name__ == '__main__':
    unittest.main()

