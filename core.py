import json, sqlite3, os
from contextlib import contextmanager
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(ROOT, 'fixtures.json')
POLICY = 'dockcheck/1'
CODES = {'release_to_review','request_receipt','escalate_variance','hold_duplicate','request_source'}
def now():
    return datetime.now(timezone.utc).isoformat()
def fixtures():
    with open(FIXTURES, encoding="utf-8") as f:
        return json.load(f)
def assess(case):
    i, p, r = (case.get(k) for k in ('invoice','order','receipt'))
    if case.get('duplicate_of'):
        return 'hold_duplicate', ['invoice','duplicate_of']
    if not p or not i or p['supplier'] != i['supplier'] or p['sku'] != i['sku'] or p['currency'] != i['currency']:
        return 'request_source', ['invoice'] + (['order'] if p else [])
    if i['qty'] > p['qty'] or abs(i['unit_cents'] - p['unit_cents']) > p['tolerance_cents']:
        return 'escalate_variance', ['invoice','order']
    if not r or r['sku'] != i['sku'] or r['qty'] < i['qty']:
        return 'request_receipt', ['invoice'] + (['receipt'] if r else [])
    return 'release_to_review', ['invoice','order','receipt']
COPY = {
    'release_to_review':'Invoice, order and receipt match. Route to AP review.',
    'request_receipt':'Ask receiving to confirm the outstanding quantity.',
    'escalate_variance':'Ask the buyer to resolve the quantity or price variance.',
    'hold_duplicate':'Hold this invoice and compare it with the earlier record.',
    'request_source':'Request a matching purchase order or correct source data.'
}
def run_agent(case, planner=None):
    action, refs = assess(case)
    trace = [{'tool':'compare_records','result':action},{'tool':'select_evidence','result':refs}]
    origin = 'rules'
    draft = None
    if planner:
        try:
            proposal = planner({k:case[k] for k in refs}, action)
            if not isinstance(proposal, dict) or proposal.get('action') != action or proposal.get('refs') != refs:
                raise ValueError('proposal violates allowed action or references')
            draft = proposal.get('draft')
            if not isinstance(draft, str) or not 1 <= len(draft.strip()) <= 500:
                raise ValueError('invalid draft')
            origin = 'model-validated'
        except Exception:
            draft = None
            origin = 'rules-fallback'
        trace.append({'tool':'validate_model_proposal','result':origin})
    return {'action':action,'refs':refs,'summary':COPY[action],'origin':origin,'draft':draft,'policy':POLICY,'trace':trace}

class Conflict(Exception):
    pass

class Store:
    def __init__(self,path):
        self.path = path
        with self.connect() as c:
            c.executescript("""
              CREATE TABLE IF NOT EXISTS reviews (
                case_id TEXT PRIMARY KEY, proposal TEXT NOT NULL, decision TEXT, reason TEXT
              );
              CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL, event TEXT NOT NULL, at TEXT NOT NULL
              );
            """)
    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=5)
        try:
            with c:
                yield c
        finally:
            c.close()
    def event(self,c,id,event):
        c.execute('INSERT INTO events(case_id,event,at) VALUES(?,?,?)',(id,event,now()))
    def review(self,id):
        with self.connect() as c:
            row = c.execute('SELECT proposal,decision,reason FROM reviews WHERE case_id=?',(id,)).fetchone()
            if row is None:
                return None
            event = [dict(event=e,at=t) for e,t in c.execute('SELECT event,at FROM events WHERE case_id=? ORDER BY seq',(id,))]
            return dict(proposal=json.loads(row[0]),decision=row[1],reason=row[2],events=event)
    def propose(self,case,planner=None):
        id = case['id']
        existing = self.review(id)
        if existing:
            return existing
        p = run_agent(case,planner)
        with self.connect() as c:
            if c.execute('INSERT OR IGNORE INTO reviews(case_id,proposal) VALUES(?,?)',(id,json.dumps(p))).rowcount:
                self.event(c,id,'proposed')
        return self.review(id)
    def decide(self,id,decision,reason):
        if decision not in ('approve','reject') or not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 300:
            raise ValueError('Choose approve or reject and give a 1–300 character reason.')
        reason = reason.strip()
        with self.connect() as c:
            updated = c.execute('UPDATE reviews SET decision=?,reason=? WHERE case_id=? AND decision IS NULL',(decision,reason,id))
            if updated.rowcount:
                self.event(c,id,decision)
            else:
                row = c.execute('SELECT decision,reason FROM reviews WHERE case_id=?',(id,)).fetchone()
                if row != (decision,reason):
                    raise Conflict('No pending review, or a different decision has already been recorded.')
        return self.review(id)

