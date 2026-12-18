"""Demand classes must not multiply a shared manufacturing unit BOM."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import convert_fc_aps as converter

PARENT='01.04.00166B'; CHILD='04.01.00395'; ORG='QYJG'

def consumption(doc):
    routes={x['operation'] for x in doc['data']['operationMaterials']
            if x['item']==PARENT and x['quantity']>0 and x['operation'].startswith('FC_OP_'+PARENT)}
    result={}
    for x in doc['data']['operationMaterials']:
        if x['operation'] in routes and x['item']==CHILD and x['quantity']<0:
            result[x['operation']]=result.get(x['operation'],0)-x['quantity']
    return result

class UnitBomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.doc=converter.build(include_alarm_demands=True)

    def test_alarm_and_stock_use_one_unit_bom(self):
        values=consumption(self.doc);self.assertTrue(values)
        for route,value in values.items():self.assertAlmostEqual(value,3,msg=route)

    def test_demands_remain_independent(self):
        demands=[x for x in self.doc['data']['demands'] if x['item']==PARENT and x['quantity']>0]
        self.assertTrue(any(x['category']=='预警' for x in demands))
        self.assertTrue(any(x['category']=='备库' for x in demands))

    def test_distinct_skipped_branches_still_add(self):
        original=converter.rows
        def rows(filename):
            if filename=='物料.xlsx':
                return list(original(filename))+[(name,ORG,name,'','自制',1,0,1) for name in ('TEST_LEFT','TEST_RIGHT')]
            if filename!='BOM.xlsx':return original(filename)
            result=[r for r in original(filename) if not(str(r[0]).strip()==PARENT and str(r[6]).strip()==ORG)]
            return result+[(PARENT,PARENT,'TEST_LEFT','左路径',1,1,ORG,True),(PARENT,PARENT,'TEST_RIGHT','右路径',1,1,ORG,True),('TEST_LEFT','左路径',CHILD,'螺母夹',3,1,ORG,False),('TEST_RIGHT','右路径',CHILD,'螺母夹',4,1,ORG,False)]
        with patch.object(converter,'rows',side_effect=rows):values=consumption(converter.build(include_alarm_demands=True))
        self.assertTrue(values)
        for value in values.values():self.assertAlmostEqual(value,7)

    def test_conflicting_org_boms_rejected(self):
        original=converter.rows
        def rows(filename):
            result=list(original(filename))
            if filename=='备库需求.xlsx':result.append((PARENT,'TEST_ORG',0,0,0,1))
            elif filename=='物料.xlsx':result.append((PARENT,'TEST_ORG','组织测试物料','','自制',1,0,1,''))
            elif filename=='BOM.xlsx':result.append((PARENT,'组织测试物料',CHILD,'螺母夹',4,1,'TEST_ORG',False))
            return result
        with patch.object(converter,'rows',side_effect=rows):
            with self.assertRaisesRegex(ValueError,'同一物料多个组织的BOM'):converter.build(include_alarm_demands=True)

if __name__=='__main__':unittest.main()
