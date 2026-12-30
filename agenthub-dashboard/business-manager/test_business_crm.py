import unittest, tempfile, pathlib, json
from business_crm import CRM

class CRMTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=pathlib.Path(self.temp.name)/'crm.sqlite'
        self.crm=CRM(self.path,[{"url":"https://example.org","name":"موقع اختبار"}])
    def tearDown(self): self.temp.cleanup()
    def client(self, **kw):
        values={"name":"اختبار","phone":"+966500000000","site":"https://example.org","location":"الرياض","currency":"SAR","agreed":"100.55","paid":"20.25","status":"جديد"}
        values.update(kw)
        return self.crm.save_client(values)
    def test_link_and_balance(self):
        c=self.client()
        self.assertEqual(c["remaining"],8030)
        d=self.crm.overview()
        self.assertEqual(d["clients"][0]["site"],"https://example.org/")
        self.assertEqual(d["totals"]["SAR"]["remaining"],8030)
        self.assertEqual(CRM(self.path).overview()["clients"][0]["id"], c["id"])
    def test_update(self):
        c=self.client()
        self.client(id=c["id"],paid="100.55")
        self.assertEqual(self.crm.overview()["clients"][0]["remaining"],0)
    def test_invalid_values(self):
        for v in [{"paid":"101"},{"agreed":"NaN"},{"phone":"bad"},{"site":"unknown.org"},{"currency":"BAD"}]:
            with self.assertRaises(ValueError): self.client(**v)
    def test_duplicate(self):
        self.client()
        with self.assertRaises(ValueError): self.client()
    def test_tasks(self):
        client=self.client()
        self.crm.save_task({"title":"متابعة","client_id":client["id"],"site":"https://example.org","due":"2027-01-01","status":"قيد العمل"})
        self.assertEqual(len(self.crm.manager_context("+966500000000")["tasks"]),1)
        self.assertEqual(self.crm.manager_context("+966500000001")["clients"],[])
    def test_no_currency_mixing(self):
        self.client()
        self.client(phone="+967770000000",currency="YER",agreed="5000",paid="0")
        self.assertEqual(set(self.crm.overview()["totals"]),{"SAR","YER"})
    def test_merge_sites(self):
        self.crm.import_sites([{"name":"جديد","site":"https://www.example.org/"},{"name":"ثاني","site":"site.test"}])
        self.assertEqual(len(self.crm.overview()["sites"]),2)
    def test_owner_gate(self):
        class Fake:
            path="/api/business/overview"
            command="GET"
            def send_json(self,status,obj):self.status=status
        f=Fake()
        self.assertTrue(self.crm.dispatch(f,lambda _:False))
        self.assertEqual(f.status,401)
if __name__=="__main__": unittest.main()
