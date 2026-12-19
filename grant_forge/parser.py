'''Grant brief parser for Grant Forge.

A brief is plain text. Sections are bracketed, fields are 'Key: value' lines,
and budget lines are 'Label 12000' or 'Label: 12000'.

    [Organization]
    Name: Riverbend Youth Collective
    Type: 501(c)(3)

    [Budget]
    Salaries 42000
    Fringe 9000

    [Narrative]
    Free text goes here.
'''

import re

KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 /&()#.'-]{0,48}?)\s*[:=]\s*(.*)$")
BUDGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9 /&()#.,'-]{1,60}?)\s*[=:]?\s+(-?\$?\s*[\d,]+(?:\.\d+)?)\s*(%|percent|k|K)?\s*$")

BUDGET_SECTIONS = ('budget', 'costs', 'budget detail', 'budget lines', 'line items')
NARRATIVE_SECTIONS = ('narrative', 'narrative draft', 'statement', 'proposal narrative', 'application narrative')


def to_amount(raw):
    '''Turn 75,000 / $ 75000 / 75k into a float. None when there is no number.'''
    if raw is None:
        return None
    text = str(raw).strip().replace('$', '').replace(' ', '').replace(',', '')
    if not text:
        return None
    mult = 1.0
    if text[-1] in 'kK':
        mult = 1000.0
        text = text[:-1]
    try:
        return float(text) * mult
    except ValueError:
        return None


class Brief:
    '''Parsed view of a grant brief. Sections, fields, budget lines, prose.'''

    def __init__(self, text):
        self.text = text or ''
        self.sections = {}
        self.order = []
        self.fields = {}
        self._parse()

    def _parse(self):
        current = 'general'
        for raw in self.text.splitlines():
            stripped = raw.strip()
            if not stripped:
                continue
            head = re.match(r'^\[(.+?)\]\s*$', stripped)
            if head:
                current = head.group(1).strip().lower()
                if current not in self.sections:
                    self.sections[current] = []
                    self.order.append(current)
                continue
            self.sections.setdefault(current, []).append(stripped)
        for name in self.order:
            self.fields[name] = self._extract_fields(name)

    def _extract_fields(self, name):
        out = {}
        loose = []
        for line in self.sections.get(name, []):
            match = KEY_RE.match(line)
            if match and name not in BUDGET_SECTIONS:
                key = match.group(1).strip()
                value = match.group(2).strip()
                if key in out:
                    out[key] = (out[key] + ' ' + value).strip()
                else:
                    out[key] = value
            else:
                loose.append(line)
        if loose:
            out['_text'] = '\n'.join(loose)
        return out

    def get(self, key, default=''):
        '''Case-insensitive lookup of a field across every section.'''
        target = key.strip().lower()
        for name in self.order:
            for fkey, fvalue in self.fields.get(name, {}).items():
                if fkey.lower() == target:
                    return fvalue
        return default

    def get_any(self, *keys):
        '''First non-empty value among the given field names.'''
        for key in keys:
            value = self.get(key).strip()
            if value:
                return value
        return ''

    def has_any(self, *keys):
        return bool(self.get_any(*keys))

    def get_in(self, section, *keys):
        '''Look up fields inside one section only. The section match is fuzzy.'''
        target = section.strip().lower()
        for name in self.order:
            if target not in name and name not in target:
                continue
            fields = self.fields.get(name, {})
            for key in keys:
                for fkey, fvalue in fields.items():
                    if fkey.lower() == key.strip().lower():
                        return fvalue
        return ''

    def section(self, name):
        return self.fields.get(name.strip().lower(), {})

    def narrative_text(self):
        '''Prose block: the narrative section, or the longest prose-like section.'''
        for name in NARRATIVE_SECTIONS:
            lines = self.sections.get(name, [])
            if lines:
                return '\n'.join(lines)
        best = ''
        for name in self.order:
            if name in BUDGET_SECTIONS:
                continue
            blob = '\n'.join(self.sections.get(name, []))
            if len(blob.split()) > len(best.split()):
                best = blob
        return best if len(best.split()) > 60 else ''

    def budget_lines(self):
        '''List of {'label': str, 'amount': float} for every dollar line.'''
        rows = []
        for name in self.order:
            if name not in BUDGET_SECTIONS:
                continue
            for line in self.sections.get(name, []):
                match = BUDGET_RE.match(line)
                if not match:
                    continue
                if match.group(3):
                    continue
                amount = to_amount(match.group(2))
                if amount is None or amount <= 0:
                    continue
                rows.append({'label': match.group(1).strip(), 'amount': amount})
        return rows

    def word_count(self):
        return len(self.text.split())


def parse_brief(text):
    return Brief(text)

