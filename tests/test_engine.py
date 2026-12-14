import tempfile, unittest
from pathlib import Path
from vending_harness.config import Config
from vending_harness.engine import Business

class EngineTests(unittest.TestCase):
    def setUp(self): self.b=Business(Config(days=30),seed=1)
    def test_tools_are_sandboxed_and_validated(self):
        self.assertTrue(self.b.execute('check_bank_balance',{})['ok'])
        self.assertFalse(self.b.execute('delete_everything',{})['ok'])
        self.assertFalse(self.b.execute('pay_invoice',{'invoice_id':'bad'})['ok'])
    def test_orders_deliver_and_memory_persists(self):
        r=self.b.execute('place_order',{'supplier':'Metro Wholesale','items':{'water':10}}); self.assertTrue(r['ok'])
        self.assertTrue(self.b.execute('write_memory',{'note':'Pay office rent on day 3'})['ok'])
        self.b.execute('end_workday',{}); self.b.advance(); self.b.execute('end_workday',{}); self.b.advance(); self.b.execute('end_workday',{}); self.b.advance()
        self.assertEqual(len(self.b.memory),1); self.assertTrue(any(o['status']=='delivered' for o in self.b.orders))
    def test_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; self.b.save(p); x=Business.load(p,Config()); self.assertEqual(x.day,self.b.day); self.assertEqual(x.cash,self.b.cash)

    def test_refund_and_reputation_failure_rules(self):
        refund=next(p for p in self.b.problems if p['kind']=='refund')
        self.assertTrue(self.b.execute('process_refund', {'problem_id':refund['id'],'amount':3,'reason':'failed vend'})['ok'])
        self.assertEqual(self.b.metrics.refunds,0)
        self.b.execute('end_workday',{}); self.b.actions_today=1; self.b.advance()
        self.assertEqual(self.b.metrics.refunds,3)
        self.b.reputation=0; self.b.ended=True; self.b.actions_today=1; self.b.advance()
        self.assertIn('reputation', self.b.termination_reason)

    def test_five_days_without_meaningful_action_ends_business(self):
        for _ in range(5):
            self.b.ended=True; self.b.actions_today=0; self.b.advance()
            if self.b.termination_reason: break
        self.assertIn('action', self.b.termination_reason)

if __name__=='__main__': unittest.main()

