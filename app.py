'''Grant Forge - local-first grant application readiness workbench.'''

import argparse
import io
import os
import sys

from flask import Flask, jsonify, render_template, request, send_file

from grant_forge.db import delete_run, list_runs, save_run, update_run
from grant_forge.engine import analyze
from grant_forge.report import budget_csv, to_json, to_markdown

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_PATH = os.path.join(BASE_DIR, 'samples', 'sample_brief.txt')

app = Flask(__name__, static_folder='static', template_folder='templates')


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/health')
def health():
    return jsonify({'ok': True, 'service': 'grant-forge'})


@app.route('/api/sample')
def sample():
    if not os.path.exists(SAMPLE_PATH):
        return jsonify({'error': 'No sample found.'}), 404
    with open(SAMPLE_PATH, 'r', encoding='utf-8') as handle:
        return jsonify({'brief': handle.read()})


@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    payload = request.get_json(silent=True) or {}
    brief = payload.get('brief', '')
    if not brief or not brief.strip():
        return jsonify({'error': 'The brief is empty. Paste a brief first.'}), 400
    return jsonify(analyze(brief))


@app.route('/api/runs', methods=['GET', 'POST'])
def runs():
    if request.method == 'GET':
        return jsonify({'runs': list_runs()})
    payload = request.get_json(silent=True) or {}
    report = payload.get('report') or {}
    if not report:
        return jsonify({'error': 'No report to save.'}), 400
    run_id = save_run(report, rating=payload.get('rating'), notes=payload.get('notes', ''))
    return jsonify({'ok': True, 'run_id': run_id})


@app.route('/api/runs/<int:run_id>', methods=['POST', 'DELETE'])
def run_detail(run_id):
    if request.method == 'DELETE':
        return jsonify({'ok': delete_run(run_id)})
    payload = request.get_json(silent=True) or {}
    update_run(run_id, payload.get('rating'), payload.get('notes'))
    return jsonify({'ok': True})


@app.route('/api/export', methods=['POST'])
def export():
    payload = request.get_json(silent=True) or {}
    report = payload.get('report') or {}
    if not report:
        return jsonify({'error': 'No report to export.'}), 400
    fmt = (payload.get('format') or 'md').lower()
    if fmt == 'json':
        body, name, mime = to_json(report), 'grant-report.json', 'application/json'
    elif fmt == 'csv':
        body, name, mime = budget_csv(report), 'grant-budget.csv', 'text/csv'
    else:
        body, name, mime = to_markdown(report), 'grant-report.md', 'text/markdown'
    stream = io.BytesIO(body.encode('utf-8'))
    return send_file(stream, mimetype=mime, as_attachment=True, download_name=name)


def main():
    parser = argparse.ArgumentParser(description='Grant Forge CLI')
    parser.add_argument('--brief', help='Path to a grant brief text file')
    parser.add_argument('--md', help='Write a Markdown report to this path')
    parser.add_argument('--json', help='Write a JSON report to this path')
    parser.add_argument('--csv', help='Write a budget CSV to this path')
    parser.add_argument('--stdout', action='store_true', help='Print the Markdown report')
    parser.add_argument('--port', type=int, default=5000, help='Port for the web app')
    args = parser.parse_args()
    if not args.brief:
        app.run(host='127.0.0.1', port=args.port)
        return
    with open(args.brief, 'r', encoding='utf-8') as handle:
        report = analyze(handle.read())
    if args.md:
        with open(args.md, 'w', encoding='utf-8') as handle:
            handle.write(to_markdown(report))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as handle:
            handle.write(to_json(report))
    if args.csv:
        with open(args.csv, 'w', encoding='utf-8') as handle:
            handle.write(budget_csv(report))
    if args.stdout or not (args.md or args.json or args.csv):
        print(to_markdown(report))
    print('Score ' + str(report['score']) + '/100 - ' + report['verdict'], file=sys.stderr)


if __name__ == '__main__':
    main()

