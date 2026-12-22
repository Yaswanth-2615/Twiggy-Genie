import json, unittest
from pathlib import Path
from guardrails import eligible, eta
class Rules(unittest.TestCase):
    def setUp(self):
        self.r={'city':'Pune','is_open':True,'lat':18.5,'lng':73.8}
        self.d={'veg_type':'veg','jain_friendly':False,'allergens':['peanut'],'prep_minutes':10}
        self.p={'city':'Pune','diet':'veg','allergens':[]}
    def test_allergy(self):
        self.p['allergens']=['peanuts']; self.assertFalse(eligible(self.d,self.r,self.p))
    def test_diet(self):
        self.d['veg_type']='nonveg'; self.assertFalse(eligible(self.d,self.r,self.p))
    def test_jain(self):
        self.p['diet']='jain'; self.assertFalse(eligible(self.d,self.r,self.p))
    def test_closed(self):
        self.r['is_open']=False; self.assertFalse(eligible(self.d,self.r,self.p))
    def test_city(self):
        self.p['city']='Delhi'; self.assertFalse(eligible(self.d,self.r,self.p))
    def test_allowed(self):
        self.assertTrue(eligible(self.d,self.r,self.p))
    def test_eta(self):
        self.assertEqual(eta(self.d,self.r,18.5,73.8),10)
    def test_dataset(self):
        p=Path(__file__).parent/'data'; r=json.loads((p/'restaurants.json').read_text()); d=json.loads((p/'dishes.json').read_text()); i=json.loads((p/'intents.json').read_text()); self.assertEqual((len(r),len(d),len(i)),(120,3000,40)); self.assertEqual(len({x['id'] for x in d}),3000); self.assertTrue(all(x['restaurant_id'] in {y['id'] for y in r} for x in d))
if __name__=='__main__': unittest.main()
