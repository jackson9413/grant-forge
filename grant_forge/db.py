'''SQLite log for Grant Forge: every analyzed brief, with a rating and notes.'''

import json
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get('GRANT_FORGE_DB') or os.path.join(BASE_DIR, 'data', 'grant_forge.db')

SCHEMA = (
    'CREATE TABLE IF NOT EXISTS runs (\n'
    '    id INTEGER PRIMARY KEY AUTOINCREMENT,\n'
    '    created_at TEXT NOT NULL,\n'
    '    org_name TEXT,\n'
    '    program TEXT,\n'
    '    funder TEXT,\n'
    '    amount REAL,\n'
    '    score INTEGER,\n'
    '    verdict TEXT,\n'
    '    rating INTEGER,\n'
    '    notes TEXT,\n'
    '    report_json TEXT\n'
    ')'
)


def connect():
    folder = os.path.dirname(DB_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def save_run(report, rating=None, notes=''):
    '''Store one analyzed brief. Returns the new run id.'''
    facts = report.get('facts', {})
    conn = connect()
    try:
        cursor = conn.execute(
            'INSERT INTO runs (created_at, org_name, program, funder, amount, score, verdict,'
            ' rating, notes, report_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (report.get('generated_at') or datetime.now().isoformat(timespec='seconds'),
             facts.get('org_name', ''), facts.get('program', ''), facts.get('funder', ''),
             facts.get('amount'), report.get('score'), report.get('verdict', ''),
             rating, notes, json.dumps(report, default=str)))
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def list_runs(limit=50):
    conn = connect()
    try:
        rows = conn.execute(
            'SELECT id, created_at, org_name, program, funder, amount, score, verdict, rating, notes'
            ' FROM runs ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_run(run_id):
    conn = connect()
    try:
        row = conn.execute('SELECT * FROM runs WHERE id = ?', (run_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        if data.get('report_json'):
            try:
                data['report'] = json.loads(data['report_json'])
            except ValueError:
                data['report'] = None
        return data
    finally:
        conn.close()


def update_run(run_id, rating=None, notes=None):
    conn = connect()
    try:
        if rating is None and notes is None:
            return False
        if rating is None:
            conn.execute('UPDATE runs SET notes = ? WHERE id = ?', (notes, run_id))
        elif notes is None:
            conn.execute('UPDATE runs SET rating = ? WHERE id = ?', (rating, run_id))
        else:
            conn.execute('UPDATE runs SET rating = ?, notes = ? WHERE id = ?', (rating, notes, run_id))
        conn.commit()
        return True
    finally:
        conn.close()


def delete_run(run_id):
    conn = connect()
    try:
        conn.execute('DELETE FROM runs WHERE id = ?', (run_id,))
        conn.commit()
        return True
    finally:
        conn.close()

