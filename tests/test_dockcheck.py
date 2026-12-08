import json, tempfile, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import handler
from core import Store, Conflict, fixtures, run_agent
from eval import evaluate

class Tests(unittest.TestCase):
    def setUp(self):
        dir=tempfile.TemporaryDirectory()
        self.addCleanup(dir.cleanup)
        self.path=Path(dir.name)/'demo.sqlite3'
        self.store=Store(self.path)
        self.cases={c['id']:c for c in fixtures()}
        self.case=self.cases['INV-4102']
    def test_routes(self):
        for c in self.cases.values():
            with self.subTest(c=c['id']):
                p=run_agent(c)
                self.assertEqual(p['action'],c['expected'])
                self.assertTrue(set(p['refs']) <= set(c))
    def test_baseline(self):
        p=evaluate()['metrics']
        self.assertEqual(p['two_way']['false_ready_for_review'],3)
        self.assertEqual(p['guarded']['false_ready_for_review'],0)
    def test_incorrect_model_cannot_route_or_change_refs(self):
        for proposal in [{'action':'release_to_review','refs':['invoice'],'draft':'Go'},
                         {'action':'request_receipt','refs':['imaginary'],'draft':'Go'}]:
            p=run_agent(self.case,lambda *_:proposal)
            self.assertEqual(p['origin'],'rules-fallback')
            self.assertEqual(p['action'],'request_receipt')
            self.assertIsNone(p['draft'])
    def test_model_can_add_draft_without_new_authority(self):
        p=run_agent(self.case,lambda evidence,action:{'action':action,'refs':list(evidence),'draft':'Check the unreceived two units.'})
        self.assertEqual(p['origin'],'model-validated')
        self.assertTrue(p['draft'])
    def test_model_failure_falls_back(self):
        def failed(*args):
            raise TimeoutError()
        self.assertEqual(run_agent(self.case,failed)['origin'],'rules-fallback')
    def test_decision_requires_proposal_and_reason(self):
        with self.assertRaises(Conflict): self.store.decide(self.case['id'],'approve','Checked')
        self.store.propose(self.case)
        with self.assertRaises(ValueError): self.store.decide(self.case['id'],'approve','   ')
    def test_idempotency_and_restart(self):
        k=self.case['id']
        self.store.propose(self.case)
        self.store.propose(self.case)
        self.store.decide(k,'approve','Checked')
        second=Store(self.path).decide(k,'approve','Checked')
        self.assertEqual([x['event'] for x in second['events']],['proposed','approve'])
        with self.assertRaises(Conflict): self.store.decide(k,'reject','Changed')
    def test_concurrent_decisions_only_one_wins(self):
        k=self.case['id']
        self.store.propose(self.case)
        def decide(d):
            try:
                self.store.decide(k,d,'Checked')
                return 'saved'
            except Conflict:
                return 'conflict'
        with ThreadPoolExecutor(2) as e:
            self.assertCountEqual(e.map(decide,['approve','reject']),['saved','conflict'])
    def test_http_flow(self):
        with ThreadingHTTPServer(('127.0.0.1',0),BaseHTTPRequestHandler) as server:
            origin=f'http://127.0.0.1:{server.server_port}'
            server.RequestHandlerClass=handler(self.store,self.cases,origin)
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            def request(path,body=None,site=origin):
                data=None if body is None else json.dumps(body).encode()
                req=Request(origin+path,data,{'Content-Type':'application/json','Origin':site})
                try:
                    with urlopen(req,timeout=3) as r:
                        raw=r.read()
                        return r.status,json.loads(raw) if r.headers.get_content_type()=='application/json' else raw
                except HTTPError as e:
                    with e:
                        return e.code,json.load(e)
            try:
                self.assertIn(b'Exception desk',request('/')[1])
                self.assertEqual(len(request('/api/cases')[1]),8)
                p='/api/cases/'+self.case['id']
                self.assertNotIn('expected',request(p)[1]['case'])
                self.assertEqual(request(p+'/propose',{},'https://example.org')[0],403)
                self.assertEqual(request(p+'/propose',[])[0],400)
                self.assertEqual(request(p+'/propose',{})[1]['proposal']['action'],'request_receipt')
                self.assertEqual(request(p+'/decide',{'decision':'approve','reason':'Reviewed'})[1]['decision'],'approve')
                self.assertEqual(request(p+'/decide',{'decision':'reject','reason':'Different'})[0],409)
            finally:
                server.shutdown()
                worker.join()
