(function () {
  'use strict';

  var state = { report: null };

  function $(id) { return document.getElementById(id); }

  function money(value) {
    if (value === null || value === undefined) { return '-'; }
    return Number(value).toLocaleString('en-US', { maximumFractionDigits: 0 });
  }

  function dec(value, digits) {
    if (value === null || value === undefined) { return '-'; }
    return Number(value).toFixed(digits === undefined ? 1 : digits);
  }

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = String(text); }
    return node;
  }

  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }

  function table(headers, rows, numCols) {
    var nums = numCols || [];
    var node = make('table');
    var head = make('thead');
    var headRow = make('tr');
    headers.forEach(function (headText) { headRow.appendChild(make('th', null, headText)); });
    head.appendChild(headRow);
    node.appendChild(head);
    var body = make('tbody');
    rows.forEach(function (cells) {
      var row = make('tr');
      cells.forEach(function (cell, index) {
        var td = make('td', nums.indexOf(index) >= 0 ? 'num' : null);
        if (cell && cell.nodeType) { td.appendChild(cell); } else {
          td.textContent = cell === null || cell === undefined ? '' : String(cell);
        }
        row.appendChild(td);
      });
      body.appendChild(row);
    });
    node.appendChild(body);
    return node;
  }

  function kv(pairs) {
    var node = make('div', 'kv');
    pairs.forEach(function (pair) {
      node.appendChild(make('div', 'k', pair[0]));
      var value = make('div');
      if (pair[1] && pair[1].nodeType) { value.appendChild(pair[1]); } else {
        value.textContent = pair[1] === null || pair[1] === undefined ? '-' : String(pair[1]);
      }
      node.appendChild(value);
    });
    return node;
  }

  function scoreClass(score) {
    if (score >= 75) { return 'good'; }
    if (score >= 50) { return 'warn'; }
    return 'bad';
  }

  function renderScore(report) {
    $('score').textContent = report.score;
    $('verdict').textContent = report.verdict;
    $('verdict-note').textContent = report.verdict_note;
    var caps = report.caps || [];
    if (caps.length) {
      var parts = caps.map(function (cap) {
        return cap.axis + ' capped at ' + cap.cap + ' (' + cap.reason + ')';
      });
      $('caps').textContent = 'Structural caps: ' + parts.join(' | ');
    } else {
      $('caps').textContent = '';
    }
  }

  function renderAxes(report) {
    var host = $('axes');
    clear(host);
    report.axes.forEach(function (axis) {
      var row = make('div', 'axis');
      row.appendChild(make('div', null, axis.name + '  (' + axis.weight + '%)'));
      var bar = make('div', 'bar');
      var fill = make('div', 'fill ' + scoreClass(axis.score));
      fill.style.width = axis.score + '%';
      bar.appendChild(fill);
      row.appendChild(bar);
      row.appendChild(make('div', 'val', axis.score + '/100'));
      host.appendChild(row);
      if (axis.caps && axis.caps.length) {
        var note = make('div', 'dim', 'capped: ' + axis.caps.join('; '));
        note.style.fontSize = '12px';
        note.style.marginLeft = '232px';
        host.appendChild(note);
      }
    });
  }

  function renderFindings(report) {
    var host = $('panel-findings');
    clear(host);
    var findings = report.findings || [];
    var counts = { critical: 0, major: 0, minor: 0 };
    findings.forEach(function (item) { counts[item.severity] += 1; });
    var summary = make('div', 'note');
    summary.textContent = findings.length + ' findings: ' + counts.critical + ' critical, ' + counts.major +
      ' major, ' + counts.minor + ' minor. Sorted worst first. Each one carries the evidence that' +
      ' triggered it, a fix, and a fallback if you cannot do the fix.';
    host.appendChild(summary);
    if (!findings.length) { host.appendChild(make('p', 'dim', 'No findings. The brief holds up.')); }
    findings.forEach(function (item) {
      var card = make('div', 'finding ' + item.severity);
      var head = make('div', 'head');
      head.appendChild(make('strong', null, item.title));
      head.appendChild(make('span', 'sev', item.severity + ' - ' + item.axis));
      card.appendChild(head);
      var list = make('dl');
      [['Evidence', item.evidence, true], ['Why it matters', item.why, false],
       ['Fix', item.fix, false], ['If you cannot', item.fallback, false]].forEach(function (row) {
        list.appendChild(make('dt', null, row[0]));
        list.appendChild(make('dd', row[2] ? 'evidence' : null, row[1]));
      });
      card.appendChild(list);
      host.appendChild(card);
    });
  }

  function renderBudget(report) {
    var host = $('panel-budget');
    clear(host);
    var budget = report.budget;
    if (!budget.lines.length) {
      host.appendChild(make('p', 'dim', 'No budget lines found in the brief.'));
    } else {
      var rows = budget.lines.map(function (line) {
        var share = budget.total_request ? Math.round(line.amount / budget.total_request * 1000) / 10 : 0;
        return [line.label, money(line.amount), line.category + '  (' + share + '%)'];
      });
      host.appendChild(table(['Line', 'Amount', 'Category'], rows, [1]));
    }
    host.appendChild(kv([
      ['Direct costs', money(budget.direct_total)],
      ['Indirect costs', money(budget.indirect_amount) + '  (' + budget.indirect_source + ')'],
      ['Funder cap', dec(budget.indirect_cap_pct, 2) + '%'],
      ['Total request', money(budget.total_request)],
      ['Cost per participant', budget.cost_per_unit ? money(budget.cost_per_unit) : 'no participant count'],
      ['Largest line share', dec(budget.largest_line_share * 100, 1) + '%'],
      ['Share of your org budget', budget.org_share ? dec(budget.org_share * 100, 1) + '%' : 'unknown'],
      ['Gap vs amount requested', budget.gap === null ? '-' : money(budget.gap)]
    ]));
    if ((budget.notes || []).length) {
      var noteList = make('ul', 'list');
      budget.notes.forEach(function (note) { noteList.appendChild(make('li', null, note)); });
      host.appendChild(noteList);
    }
    var cats = Object.keys(budget.category_totals || {});
    if (cats.length) {
      host.appendChild(make('h3', null, 'By category'));
      var catRows = cats.map(function (cat) {
        var amount = budget.category_totals[cat];
        var share = budget.total_request ? dec(amount / budget.total_request * 100, 1) + '%' : '-';
        return [cat, money(amount), share];
      });
      host.appendChild(table(['Category', 'Amount', 'Share'], catRows, [1]));
    }
  }

  function renderNarrative(report) {
    var host = $('panel-narrative');
    clear(host);
    var nar = report.narrative;
    host.appendChild(kv([
      ['Words', nar.word_count],
      ['Sentences', nar.sentence_count],
      ['Average sentence length', dec(nar.avg_sentence_words, 1) + ' words'],
      ['Readability', nar.readability_band],
      ['Flesch-Kincaid grade', nar.flesch_kincaid === null ? '-' : nar.flesch_kincaid],
      ['Jargon density', dec(nar.jargon_per_100, 2) + ' per 100 words'],
      ['Numbers found', nar.numbers_found],
      ['Outcome language', (nar.outcome_terms || []).join(', ') || 'none'],
      ['Measurable', nar.measurable ? 'yes' : 'no']
    ]));
    if ((nar.jargon || []).length) {
      host.appendChild(make('h3', null, 'Jargon found'));
      host.appendChild(table(['Term', 'Count'], nar.jargon.map(function (row) {
        return [row.term, row.count];
      }), [1]));
    }
    if ((nar.uncited_claims || []).length) {
      host.appendChild(make('h3', null, 'Claims without evidence'));
      var claims = make('ul', 'list');
      nar.uncited_claims.forEach(function (row) { claims.appendChild(make('li', null, row.sentence)); });
      host.appendChild(claims);
    }
    if ((nar.weak_openers || []).length) {
      host.appendChild(make('h3', null, 'Sentences that start with an intention'));
      var weak = make('ul', 'list');
      nar.weak_openers.forEach(function (row) { weak.appendChild(make('li', null, row.sentence)); });
      host.appendChild(weak);
    }
    if ((nar.long_sentences || []).length) {
      host.appendChild(make('h3', null, 'Long sentences'));
      var long = make('ul', 'list');
      nar.long_sentences.forEach(function (row) {
        long.appendChild(make('li', null, row.words + ' words: ' + row.sentence));
      });
      host.appendChild(long);
    }
  }

  function renderTimeline(report) {
    var host = $('panel-timeline');
    clear(host);
    var timeline = report.timeline;
    var note = make('div', 'note', timeline.note);
    host.appendChild(note);
    if (timeline.days_left !== null && timeline.days_left !== undefined) {
      host.appendChild(kv([['Deadline', timeline.deadline], ['Days left', timeline.days_left]]));
    }
    var list = make('ul', 'timeline');
    (timeline.items || []).forEach(function (row) {
      var item = make('li', row.past ? 'past' : null);
      item.appendChild(make('div', 'when', row.date));
      var what = make('div', 'what');
      what.appendChild(make('strong', null, row.name));
      what.appendChild(make('span', null, row.detail));
      item.appendChild(what);
      list.appendChild(item);
    });
    host.appendChild(list);
  }

  function renderChecklist(report) {
    var host = $('panel-checklist');
    clear(host);
    var note = make('div', 'note', 'Attachments and registrations a funder usually asks for, with an owner for each. Mark the ones you already have.');
    host.appendChild(note);
    var rows = (report.checklist || []).map(function (row) {
      var kind = row.requirement === 'required' ? 'required' : (row.requirement === 'recommended' ? 'recommended' : 'optional');
      var chip = make('span', 'chip ' + kind, row.requirement);
      return [row.name, chip, row.owner, row.note];
    });
    host.appendChild(table(['Item', 'Requirement', 'Owner', 'Note'], rows));
  }

  function renderOutline(report) {
    var host = $('panel-outline');
    clear(host);
    host.appendChild(make('div', 'note', 'A section plan with word budgets. Write to the need, not to the page.'));
    var list = make('ul', 'list');
    (report.outline || []).forEach(function (row) {
      var item = make('li');
      item.appendChild(make('strong', null, row.section + ' (' + row.word_budget + ' words) '));
      item.appendChild(document.createTextNode(row.prompt));
      list.appendChild(item);
    });
    host.appendChild(list);
  }

  function renderDraft(report) {
    var host = $('panel-draft');
    clear(host);
    host.appendChild(make('div', 'note', 'A first draft assembled from the brief. Bracketed lines are the pieces still missing.'));
    var pre = make('pre', 'draft', report.draft || '');
    host.appendChild(pre);
  }

  function renderLog() {
    var host = $('panel-log');
    clear(host);
    host.appendChild(make('div', 'note', 'Saved briefs with a rating, so you can compare applications over time.'));
    fetch('/api/runs').then(function (response) { return response.json(); }).then(function (data) {
      var runs = data.runs || [];
      if (!runs.length) {
        host.appendChild(make('p', 'dim', 'No saved briefs yet.'));
        return;
      }
      var rows = runs.map(function (row) {
        var select = make('select');
        [1, 2, 3, 4, 5].forEach(function (value) {
          var option = make('option', null, String(value));
          option.value = String(value);
          if (row.rating === value) { option.selected = true; }
          select.appendChild(option);
        });
        select.addEventListener('change', function () {
          fetch('/api/runs/' + row.id, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ rating: Number(select.value) })
          });
        });
        var remove = make('button', 'ghost', 'Delete');
        remove.addEventListener('click', function () {
          fetch('/api/runs/' + row.id, { method: 'DELETE' }).then(function () { renderLog(); });
        });
        return [row.id, row.created_at, row.org_name, row.program, row.funder,
                money(row.amount), row.score, select, remove];
      });
      host.appendChild(table(['Id', 'Saved', 'Org', 'Program', 'Funder', 'Amount', 'Score', 'Rating', ''], rows, [5, 6]));
    });
  }

  function showError(message) {
    var box = $('error');
    box.textContent = message;
    box.classList.remove('hidden');
  }

  function clearError() { $('error').classList.add('hidden'); }

  function render(report) {
    $('empty').classList.add('hidden');
    $('result').classList.remove('hidden');
    renderScore(report);
    renderAxes(report);
    renderFindings(report);
    renderBudget(report);
    renderNarrative(report);
    renderTimeline(report);
    renderChecklist(report);
    renderOutline(report);
    renderDraft(report);
    renderLog();
  }

  function analyze() {
    var brief = $('brief').value;
    if (!brief || !brief.trim()) { showError('Paste a brief first.'); return; }
    clearError();
    var button = $('analyze');
    button.disabled = true;
    button.textContent = 'Analyzing...';
    fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ brief: brief })
    }).then(function (response) {
      return response.json().then(function (data) { return { ok: response.ok, data: data }; });
    }).then(function (result) {
      button.disabled = false;
      button.textContent = 'Analyze brief';
      if (!result.ok) { showError(result.data.error || 'Analysis failed.'); return; }
      state.report = result.data;
      render(result.data);
    }).catch(function (error) {
      button.disabled = false;
      button.textContent = 'Analyze brief';
      showError(String(error));
    });
  }

  function exportFile(format) {
    if (!state.report) { showError('Analyze a brief first.'); return; }
    fetch('/api/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report: state.report, format: format })
    }).then(function (response) { return response.blob(); }).then(function (blob) {
      var url = URL.createObjectURL(blob);
      var link = make('a');
      link.href = url;
      link.download = 'grant-report.' + format;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    });
  }

  function saveRun() {
    if (!state.report) { showError('Analyze a brief first.'); return; }
    fetch('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report: state.report })
    }).then(function () { renderLog(); });
  }

  document.addEventListener('DOMContentLoaded', function () {
    $('analyze').addEventListener('click', analyze);
    $('clear').addEventListener('click', function () { $('brief').value = ''; clearError(); });
    $('sample').addEventListener('click', function () {
      fetch('/api/sample').then(function (response) { return response.json(); }).then(function (data) {
        $('brief').value = data.brief || '';
        analyze();
      });
    });
    $('save').addEventListener('click', saveRun);
    var exportButtons = document.querySelectorAll('[data-export]');
    Array.prototype.forEach.call(exportButtons, function (button) {
      button.addEventListener('click', function () { exportFile(button.getAttribute('data-export')); });
    });
    var tabs = document.querySelectorAll('.tab');
    Array.prototype.forEach.call(tabs, function (tab) {
      tab.addEventListener('click', function () {
        Array.prototype.forEach.call(tabs, function (other) { other.classList.remove('active'); });
        tab.classList.add('active');
        var names = ['findings', 'budget', 'narrative', 'timeline', 'checklist', 'outline', 'draft', 'log'];
        var target = tab.getAttribute('data-panel');
        names.forEach(function (name) {
          $('panel-' + name).classList.toggle('hidden', name !== target);
        });
      });
    });
    renderLog();
  });
}());

