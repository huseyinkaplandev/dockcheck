"""Executable scenario comparison. No network or model calls."""
import json
from core import fixtures, run_agent

REVIEW = 'release_to_review'
def baseline(c):
    i,p=c['invoice'],c.get('order')
    return REVIEW if p and all(i[k]==p[k] for k in ('supplier','sku','currency')) and i['qty']<=p['qty'] and abs(i['unit_cents']-p['unit_cents'])<=p['tolerance_cents'] else 'manual_review'

def evaluate():
    rows = [{ 'case':c['id'], 'expected':c['expected'], 'two_way':baseline(c),
              'guarded':run_agent(c)['action'] } for c in fixtures()]
    n = len(rows)
    metrics = {}
    for name in ('two_way','guarded'):
        metrics[name] = {
            'exact_routes': sum(r[name]==r['expected'] for r in rows),
            'correct_review_gate': sum((r[name]==REVIEW)==(r['expected']==REVIEW) for r in rows),
            'false_ready_for_review':sum(r[name]==REVIEW and r['expected']!=REVIEW for r in rows)
        }
    return {'cases':n,'metrics':metrics,'results':rows}

if __name__ == '__main__':
    report = evaluate()
    print(json.dumps(report,indent=2))
    if report['metrics']['guarded']['exact_routes'] != report['cases']:
        raise SystemExit(1)
