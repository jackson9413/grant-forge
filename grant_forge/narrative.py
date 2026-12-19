'''Narrative analysis for Grant Forge: readability, jargon, evidence and outcomes.'''

import re

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")

JARGON = (
    'leverage', 'synergy', 'synergistic', 'holistic', 'robust', 'cutting-edge', 'best-in-class',
    'paradigm', 'scalable', 'seamless', 'innovative', 'empower', 'empowerment', 'facilitate',
    'stakeholder', 'stakeholders', 'utilize', 'deliverables', 'ecosystem', 'transformative',
    'game-changing', 'spearhead', 'multifaceted', 'underscore', 'underscores', 'pivotal',
    'foster', 'fostering', 'cultivate', 'value-add', 'value proposition', 'state-of-the-art',
    'at the forefront', 'moreover', 'furthermore', 'heretofore', 'aforementioned', 'in order to',
    'unlock', 'unleash', 'journey', 'passionate', 'vibrant', 'tapestry', 'testament',
    'showcase', 'tackle', 'navigate', 'landscape', 'realm', 'bandwidth', 'circle back',
    'low-hanging fruit', 'move the needle', 'north star', 'deliver on', 'world-class',
    'best practices', 'thought leader', 'synergize', 'ideate', 'operationalize',
)

CLAIM_PATTERNS = (
    r'\bproven\b', r'\bdemonstrat\w+', r'\bresearch shows\b', r'\bstudies show\b',
    r'\bevidence[- ]based\b', r'\bbest practice', r'\bproven track record\b',
    r'\bsuccess rate', r'\bhigh[- ]performing\b', r'\bdata shows\b', r'\bevaluation found\b',
)

EVIDENCE_MARKERS = (
    r'\d', r'\[[0-9]', r'\(\s*[A-Z][a-zA-Z]+\s*,?\s*(19|20)\d\d', r'https?://',
    r'\bet al\.?', r'\bper\s+\w+\s+(study|report|review)\b', r'\baccording to\b',
)

WEAK_OPENERS = ('will be', 'aims to', 'seeks to', 'plans to', 'is intended to', 'hopes to',
                 'would like to', 'intends to', 'looks to')

OUTCOME_TERMS = ('increase', 'decrease', 'reduce', 'improve', 'serve', 'reach', 'graduate',
                 'retain', 'participate', 'complete', 'pass', 'earn', 'train', 'mentor',
                 'employ', 'advance', 'close', 'lower', 'raise', 'exit', 'enroll')


def count_syllables(word):
    '''Rough syllable count, good enough for a readability band.'''
    text = word.lower().strip("'-")
    if not text:
        return 0
    count = 0
    previous_vowel = False
    for char in text:
        is_vowel = char in 'aeiouy'
        if is_vowel and not previous_vowel:
            count += 1
        previous_vowel = is_vowel
    if text.endswith('e') and count > 1:
        count -= 1
    return max(1, count)


def split_sentences(text):
    return [part.strip() for part in re.split(r'(?<=[.!?])\s+', (text or '').strip()) if part.strip()]


def flesch_kincaid(words, sentences, syllables):
    if not words or not sentences:
        return None
    grade = 0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59
    return round(max(0.0, grade), 1)


def jargon_hits(text):
    '''Count grant jargon. Returns list of {'term', 'count'} sorted by count.'''
    low = (text or '').lower()
    hits = []
    for term in JARGON:
        if ' ' in term or '-' in term:
            count = low.count(term)
        else:
            count = len(re.findall(r'\b' + re.escape(term) + r'\b', low))
        if count:
            hits.append({'term': term, 'count': count})
    hits.sort(key=lambda row: (-row['count'], row['term']))
    return hits


def analyze_narrative(text):
    '''Full narrative profile: length, readability, jargon, evidence, outcomes.'''
    text = text or ''
    words = WORD_RE.findall(text)
    sentences = split_sentences(text)
    word_count = len(words)
    sentence_count = len(sentences)
    avg_sentence = round(word_count / sentence_count, 1) if sentence_count else 0.0
    syllables = sum(count_syllables(word) for word in words)
    grade = flesch_kincaid(word_count, sentence_count, syllables)

    jargon = jargon_hits(text)
    jargon_count = sum(row['count'] for row in jargon)
    jargon_per_100 = round(jargon_count * 100.0 / word_count, 2) if word_count else 0.0

    long_sentences = []
    for sentence in sentences:
        length = len(WORD_RE.findall(sentence))
        if length > 30:
            long_sentences.append({'sentence': sentence[:220], 'words': length})
    long_sentences.sort(key=lambda row: -row['words'])

    weak = []
    for sentence in sentences:
        low = sentence.lower()
        head = ' '.join(WORD_RE.findall(low)[:6])
        for opener in WEAK_OPENERS:
            if opener in head:
                weak.append({'sentence': sentence[:220], 'opener': opener})
                break

    uncited = []
    for sentence in sentences:
        low = sentence.lower()
        if not any(re.search(pattern, low) for pattern in CLAIM_PATTERNS):
            continue
        if any(re.search(pattern, sentence) for pattern in EVIDENCE_MARKERS):
            continue
        uncited.append({'sentence': sentence[:220]})

    numbers = len(re.findall(r'\d', text))
    outcome_terms = sorted({term for term in OUTCOME_TERMS if re.search(r'\b' + term + r'(s|ed|ing)?\b', text.lower())})
    measurable = bool(numbers and outcome_terms)

    if grade is None:
        band = 'no narrative'
    elif grade <= 9:
        band = 'plain (grade 9 or lower)'
    elif grade <= 12:
        band = 'reviewer-friendly (grade 10-12)'
    elif grade <= 16:
        band = 'dense (grade 13-16)'
    else:
        band = 'very dense (grade 17+)'

    return {
        'word_count': word_count,
        'sentence_count': sentence_count,
        'avg_sentence_words': avg_sentence,
        'flesch_kincaid': grade,
        'readability_band': band,
        'jargon': jargon[:12],
        'jargon_count': jargon_count,
        'jargon_per_100': jargon_per_100,
        'long_sentences': long_sentences[:5],
        'weak_openers': weak[:8],
        'uncited_claims': uncited[:8],
        'numbers_found': numbers,
        'outcome_terms': outcome_terms,
        'measurable': measurable,
        'has_text': word_count > 0,
    }

