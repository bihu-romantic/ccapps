#!/usr/bin/env python3
"""Expand the machining fixture with linked, reproducible business inputs.

Data preparation only. Forecasting, inventory math, supply, scheduling and quote
amounts are computed by the existing C++ engines after these inputs are saved.
"""
import argparse
import calendar
from datetime import datetime, time, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import random
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
os.environ.setdefault('POSTGRES_HOST','127.0.0.1')
SOURCE='机加工完整案例'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',default='scenario3')
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--quotes',action='store_true')
    args=parser.parse_args()
    config=json.loads((ROOT/'demo_data/jobshop/business_case.json').read_text())
    if not args.apply:
        print(json.dumps({'database':args.database,'case':config['名称'],
                         'new_products':[r['name'] for r in config['products']],
                         'new_materials':[r['name'] for r in config['new_raw']]},ensure_ascii=False,indent=2))
        return
    import django
    django.setup()
    from django.db import transaction,connections
    from ccAPPSdb.common.models import Parameter
    from ccAPPSdb.input.models import (Calendar,CalendarBucket,Customer,Supplier,Location,
        Item,Resource,Operation,OperationMaterial,OperationResource,ItemSupplier,
        Buffer,Demand,OperationPlan,OperationPlanMaterial,OperationPlanResource)
    from ccAPPSdb.forecast.models import Forecast
    from ccAPPSdb.safetystock.models import Segment
    from ccAPPSdb.quote.models import DeliveryQuote
    db=args.database;anchor=datetime.fromisoformat(config['anchor']);rng=random.Random(config['random_seed'])
    forever=datetime(2030,12,31);begin=datetime(2024,1,1)
    report={'database':db,'case':config['名称'],'anchor':config['anchor']}
    def up(model,name,**fields):
        return model.objects.using(db).update_or_create(name=name,defaults={**fields,'source':SOURCE})[0]
    def workday(value):
        while value.weekday()>=5:value+=timedelta(days=1)
        return value
    def bucket(cal,start,end,value,priority,days=(True,True,True,True,True,False,False),hours=(time.min,time(23,59,59))):
        CalendarBucket.objects.using(db).create(calendar_id=cal,startdate=start,enddate=end,value=value,priority=priority,
            monday=days[0],tuesday=days[1],wednesday=days[2],thursday=days[3],friday=days[4],saturday=days[5],sunday=days[6],
            starttime=hours[0],endtime=hours[1],source=SOURCE)
    def shifts(name,night=False):
        up(Calendar,name,defaultvalue=0,description='工作日班次；单台设备能力为一，不以百分比代替台数。')
        CalendarBucket.objects.using(db).filter(calendar_id=name).delete()
        if night:bucket(name,begin,forever,1,1)
        else:
            bucket(name,begin,forever,1,1,hours=(time(8),time(12)))
            bucket(name,begin,forever,1,2,hours=(time(13),time(17)))
    def stock(item,quantity,minimum=0):
        Buffer.objects.using(db).update_or_create(item_id=item,location_id='工厂',batch='',defaults={
            'onhand':quantity,'minimum':minimum,'maximum':0,'type':'default','source':SOURCE,
            'description':'计划起点可用库存；毛坯、半成品和成品按件计量。'})
    def purchase(item,supplier,cost,lead,pack,priority=1):
        ItemSupplier.objects.using(db).update_or_create(item_id=item,location_id='工厂',supplier_id=supplier,priority=priority,
            defaults={'cost':Decimal(str(cost)),'leadtime':timedelta(days=lead),'sizeminimum':pack,'sizemultiple':pack,
                      'batchwindow':timedelta(days=7),'transport_cost_per_unit':Decimal('2.5'),'source':SOURCE})
    with transaction.atomic(using=db):
        with connections[db].cursor() as cursor:cursor.execute('select pg_advisory_xact_lock(%s)',[0x494E56504C414E])
        # These are actual open orders in the original fixture, despite their
        # old "预测" name. Keep every quantity/date and repair references atomically.
        originals=list(Demand.objects.using(db).filter(status='open',name__startswith='预测 ').values_list('name',flat=True))
        if originals:
            with connections[db].cursor() as cursor:
                cursor.execute('set constraints all deferred')
                for old in originals:
                    new='SO-JG-L-'+old.removeprefix('预测 ')
                    if Demand.objects.using(db).filter(pk=new).exists():
                        raise ValueError('订单编号已存在：'+new)
                    cursor.execute('update demand set name=%s,category=%s,description=%s where name=%s',
                        [new,'分批销售订单','原案例的客户交付明细，数量和交期保持原样。',old])
                    cursor.execute('update operationplan set demand_id=%s where demand_id=%s',[new,old])
            report['renamed_legacy_orders']=len(originals)
        up(Calendar,'标准周',defaultvalue=0,description='周一至周五为工作日。')
        CalendarBucket.objects.using(db).filter(calendar_id='标准周').delete();bucket('标准周',begin,forever,1,1)
        shifts('工作时段');shifts('热处理日历',night=True)
        Location.objects.using(db).filter(name='工厂').update(description='华辰精密机械零部件厂，机加与检验集中在同一工厂。',available_id='标准周')
        for name in config['new_customers']:
            up(Customer,name,owner_id='全部客户',description='长期配套与滚动补单客户。',category='工业客户')
        for name in ['钢材供应商','华东有色金属','不锈钢材料供应商','精工标准件供应商','应急材料供应商']:
            up(Supplier,name,available_id='标准周',description='采购路径维护交期、起订量、整包倍数和运费。',category='材料供应商')
        for parent,row in config['equipment_groups'].items():
            up(Resource,parent,type='default',maximum=1,maximum_calendar_id=None,available_id='工作时段',location_id='工厂',
               owner_id=None,cost=row['rate'],constrained=True,category='设备组',description='')
            for index,name in enumerate(row['members']):
                up(Resource,name,type='default',maximum=1,maximum_calendar_id=None,available_id='工作时段',location_id='工厂',
                   owner_id=parent,cost=row['rate']+index*5,constrained=True,efficiency=100,
                   category='设备',description='')
        for name,rate,cal in [('热处理炉',180,'热处理日历'),('清洗台',35,'工作时段')]:
            up(Resource,name,type='default',maximum=1,maximum_calendar_id=None,available_id=cal,location_id='工厂',owner_id=None,
               cost=rate,constrained=True,category='设备',description='')
        for name,offset in config['maintenance']:
            cal=name+'检修日历';shifts(cal);start=workday(anchor+timedelta(days=offset))
            bucket(cal,start,start+timedelta(days=1),0,-10,days=(True,)*7)
            Resource.objects.using(db).filter(name=name).update(available_id=cal,description='')
        Item.objects.using(db).filter(category='finished good').update(category='成品',uom='件')
        Item.objects.using(db).filter(category='raw material').update(category='原材料',uom='件')
        Item.objects.using(db).filter(category='WIP').update(category='半成品',uom='件')
        legacy={'钢棒Ø50mm':(70,120,7,10),'钢板10mm':(65,80,5,5),'钢块100mm':(65,200,6,5)}
        for item,(quantity,cost,lead,pack) in legacy.items():
            Item.objects.using(db).filter(name=item).update(description='定尺机加工毛坯，按件计量；成本为每件毛坯价格。',category='原材料',uom='件')
            stock(item,quantity);purchase(item,'钢材供应商',cost,lead,pack)
            purchase(item,'应急材料供应商',cost*1.15,3,pack,2)
        for row in config['new_raw']:
            up(Item,row['name'],owner_id='全部物料',category='原材料',subcategory='标准件' if row['name']=='螺纹堵头M12' else '定尺毛坯',
               uom='件',cost=Decimal(str(row['cost'])),description=row['description'])
            stock(row['name'],row['stock']);purchase(row['name'],row['supplier'],row['cost'],row['lead_days'],row['pack'])
        for product in config['products']:
            prior=product['raw']
            for step_index,(opname,output,resource,minutes) in enumerate(product['steps']):
                finished=output==product['name']
                up(Item,output,owner_id='全部物料',category='成品' if finished else '半成品',subcategory=product['family'],uom='件',
                   cost=product['price'] if finished else max(1,product['price']*(step_index+1)/(len(product['steps'])+1)),
                   description=f"{product['name']}的{'交付成品' if finished else '工序中间件'}。")
                up(Operation,opname,type='time_per',item_id=output,location_id='工厂',duration=timedelta(minutes=5),
                   duration_per=timedelta(minutes=minutes),sizeminimum=20,sizemultiple=5,sizemaximum=50,cost=Decimal('1.5'),
                   batchwindow=timedelta(days=7),priority=1,category='机加工',description=f'{product["name"]}，第{step_index+1}道工序。')
                expected={prior:Decimal('-1'),output:Decimal('1')}
                for component,qty in product.get('extra_components',{}).get(opname,[]):expected[component]=-Decimal(str(qty))
                OperationMaterial.objects.using(db).filter(operation_id=opname).exclude(item_id__in=expected).delete()
                for item,qty in expected.items():
                    OperationMaterial.objects.using(db).update_or_create(operation_id=opname,item_id=item,
                        defaults={'quantity':qty,'type':'end' if qty>0 else 'start','priority':1,'source':SOURCE})
                OperationResource.objects.using(db).update_or_create(operation_id=opname,resource_id=resource,
                    defaults={'quantity':1,'priority':1,'source':SOURCE})
                prior=output
            stock(product['name'],5 if product['pattern']!='spare' else 12)
        # Consolidate the artificial one-piece daily requests into shop lots,
        # without changing any original customer order or its quantity.
        Operation.objects.using(db).filter(location_id='工厂').update(
            batchwindow=timedelta(days=7),sizeminimum=20,sizemultiple=5,sizemaximum=50)
        Operation.objects.using(db).filter(name__in=[s[0] for p in config['products'] if p['pattern']=='spare' for s in p['steps']]).update(
            sizeminimum=5,sizemultiple=5,sizemaximum=20)
        Operation.objects.using(db).filter(name__in=[s[0] for p in config['products'] if p['pattern']=='rolling' for s in p['steps']]).update(
            sizeminimum=10,sizemultiple=5,sizemaximum=30)
        Operation.objects.using(db).filter(name='齿轮热处理').update(sizeminimum=20,sizemultiple=10,sizemaximum=40,description='成批热处理，单炉最多四十件。')
        # 半成品缓冲：schedule-only + GA precheck 会扫描真实流水；
        # 起点在制过低时，解码器通过后仍可能在导出校验报缺料。
        for item in Item.objects.using(db).filter(category='半成品').values_list('name', flat=True):
            stock(item, 80)
        for item,qty in [
            ('钢棒Ø50mm',120),('钢板10mm',120),('钢块100mm',200),
            ('铝棒Ø80mm',100),('黄铜棒Ø25mm',100),('不锈钢棒Ø30mm',100),
            ('铝块100mm',100),('螺纹堵头M12',500),
        ]:stock(item,qty)
        Segment.objects.using(db).update_or_create(name='机加工原料库',defaults={'query':"item.category = '原材料'",
            'description':'钢材、有色金属毛坯及标准件；半成品和成品按生产需求流转。','source':SOURCE})
        # Native engines read these normal parameters, not a second planning implementation.
        params={
            'currentdate':anchor.strftime('%Y-%m-%d %H:%M:%S'),
            'plan.individualPoolResources':'true',
            'ga.population':'20','ga.generations':'15','ga.time_limit_seconds':'30',
            'ga.timeout_seconds':'90','ga.material_mode':'postcheck',
        }
        for key,value in params.items():Parameter.objects.using(db).update_or_create(name=key,defaults={'value':value})
        # Keep the original 4,236 orders. Add genuine daily dated sample events,
        # not a uniform split of one monthly total.
        pairs=[]
        for item,pattern in config['legacy_patterns'].items():
            for customer in config['new_customers'][:2]:pairs.append((item,customer,pattern))
        for product in config['products']:
            customers=config['new_customers'][1:] if product['pattern']=='rolling' else config['new_customers'][:3]
            for customer in customers:pairs.append((product['name'],customer,product['pattern']))
        demands=[]
        for pair_index,(item,customer,pattern) in enumerate(pairs):
            for month_index in range(24):
                absolute=(anchor.year*12+anchor.month-1)-23+month_index
                year,month=absolute//12,absolute%12+1
                days=[d for d in range(1,calendar.monthrange(year,month)[1]+1) if datetime(year,month,d).weekday()<5 and datetime(year,month,d)<anchor]
                count=1 if pattern=='spare' else 3
                if pattern=='spare' and (month_index+pair_index)%3:continue
                for order_index,d in enumerate(sorted(rng.sample(days,count))):
                    qty=rng.randint(2,5) if pattern=='spare' else rng.randint(5,11)
                    if month in (3,4,9,10) and pattern!='spare':qty+=2
                    demands.append(Demand(name=f'JG-H-{pair_index+1:02d}-{year}{month:02d}-{order_index+1}',
                        item_id=item,customer_id=customer,location_id='工厂',quantity=qty,due=datetime(year,month,d,17),status='closed',
                        description='已完成的客户分批采购记录。',category='历史销售',priority=20,source=SOURCE))
            horizon=180 if pattern=='stable' else 45 if pattern=='rolling' else 30
            step=14 if pattern=='stable' else 15
            for order_index,offset in enumerate(range(10+pair_index%5,horizon,step)):
                qty=rng.randint(13,18) if pattern=='stable' else rng.randint(5,9) if pattern=='rolling' else rng.randint(1,3)
                due=workday(anchor+timedelta(days=offset)).replace(hour=17)
                demands.append(Demand(name=f'JG-SO-{pair_index+1:02d}-{order_index+1:02d}',item_id=item,customer_id=customer,
                    location_id='工厂',quantity=qty,due=due,status='open',priority=10 if pattern=='stable' else 20,
                    minshipment=1,maxlateness=timedelta(days=14),category='长期分批订单' if pattern=='stable' else '滚动订单' if pattern=='rolling' else '备件订单',
                    description='按约定日期交付的客户分批订单。',source=SOURCE))
        existing=set(Demand.objects.using(db).filter(name__in=[d.name for d in demands]).values_list('name',flat=True))
        Demand.objects.using(db).bulk_create([d for d in demands if d.name not in existing],batch_size=500)
        report['new_orders']=len(demands)-len(existing)
        for item,customer in Demand.objects.using(db).filter(status='closed').values_list('item_id','customer_id').distinct():
            Forecast.objects.using(db).get_or_create(item_id=item,location_id='工厂',customer_id=customer,defaults={
                'name':f'{item} @ 工厂 @ {customer}','method':'automatic','planned':True,'discrete':True,
                'description':'根据已完成的每日客户需求生成预测。','source':SOURCE})
        products=list(Item.objects.using(db).filter(category='成品').values_list('name',flat=True))
        for item in products:
            Forecast.objects.using(db).get_or_create(item_id=item,location_id='工厂',customer_id='全部客户',defaults={
                'name':f'{item} @ 工厂 @ 全部客户','method':'automatic','planned':True,'discrete':True,
                'description':'该成品全部客户需求的汇总预测。','source':SOURCE})
        # Frozen supply inputs: receipts already on the way and two shop orders.
        for index,(item,qty,offset,supplier,lead) in enumerate([
            ('钢棒Ø50mm',40,4,'钢材供应商',7),('铝棒Ø80mm',60,7,'华东有色金属',7),('螺纹堵头M12',400,3,'精工标准件供应商',5)],1):
            finish=workday(anchor+timedelta(days=offset)).replace(hour=9)
            OperationPlan.objects.using(db).get_or_create(reference=f'PO-JG-ZT-{index:03d}',defaults={
                'type':'PO','status':'confirmed','item_id':item,'location_id':'工厂','supplier_id':supplier,'quantity':qty,
                'startdate':finish-timedelta(days=lead),'enddate':finish,'source':SOURCE})
        for reference,op,item,raw,qty,offset,hours,resource in [
            ('MO-JG-ZZ-001','轴车削','车削轴','钢棒Ø50mm',12,1,6,'数控车床01'),
            ('MO-JG-ZZ-002','法兰盘钻孔','钻孔法兰坯','铣削法兰坯',8,2,2,'钻攻中心01')]:
            start=workday(anchor+timedelta(days=offset)).replace(hour=8);finish=start+timedelta(hours=hours)
            if hours>4:finish+=timedelta(hours=1)  # Lunch break.
            plan,created=OperationPlan.objects.using(db).get_or_create(reference=reference,defaults={
                'type':'MO','status':'confirmed','operation_id':op,'item_id':item,'location_id':'工厂','quantity':qty,
                'startdate':start,'enddate':finish,'source':SOURCE})
            if created:
                OperationPlanMaterial.objects.using(db).bulk_create([
                    OperationPlanMaterial(operationplan_id=reference,item_id=raw,location_id='工厂',quantity=-qty,flowdate=start,status='confirmed',source=SOURCE),
                    OperationPlanMaterial(operationplan_id=reference,item_id=item,location_id='工厂',quantity=qty,flowdate=finish,status='confirmed',source=SOURCE)])
                OperationPlanResource.objects.using(db).create(operationplan_id=reference,resource_id=resource,quantity=1,status='confirmed',source=SOURCE)
        for model in [Item,Customer,Resource,Location]:
            model.objects.using(db).update(lft=None,rght=None,lvl=None);model.rebuildHierarchy(database=db)
        if args.quotes:
            for index,item in enumerate(products):
                for line,qty in enumerate([8,24],1):
                    name=f'JG-QT-{index+1:02d}-{line:02d}';key=uuid.uuid5(uuid.NAMESPACE_URL,'ccapps:jobshop:quote:'+name)
                    DeliveryQuote.objects.using(db).get_or_create(pk=key,defaults={'name':name,'item_id':item,
                        'customer_id':config['new_customers'][index%4],'location_id':'工厂','quantity':qty,
                        'due':workday(anchor+timedelta(days=28+line*7)).replace(hour=17),'priority':10+index,
                        'minshipment':1,'maxlateness':timedelta(days=14),'owner':'机加工销售组',
                        'description':f'{item}分批采购询价，数量{qty}件。','demand_name':'CTP-'+key.hex})
        report['counts']={m.__name__:m.objects.using(db).count() for m in [Item,Customer,Supplier,Resource,Operation,OperationMaterial,Buffer,Demand,Forecast,DeliveryQuote]}
        report['products']=products
    print(json.dumps(report,ensure_ascii=False,indent=2));connections.close_all()


if __name__=='__main__':main()
