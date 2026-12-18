"""Configured inventory flow directions, independent of saved plan quantities."""
from collections import defaultdict
from django.db.models import Q
from ccAPPSdb.input.models import ItemSupplier, ItemDistribution, Operation, OperationMaterial


def configured_flow_routes(database, buffers, moment):
    result=defaultdict(list)
    points=list(buffers)
    def active(query):
        return query.filter(Q(effective_start__isnull=True)|Q(effective_start__lte=moment),
                            Q(effective_end__isnull=True)|Q(effective_end__gt=moment))
    purchases=list(active(ItemSupplier.objects.using(database).filter(priority__gt=0)))
    transfers=list(active(ItemDistribution.objects.using(database).filter(priority__gt=0)))
    operations=list(active(Operation.objects.using(database).filter(priority__gt=0)))
    materials=list(active(OperationMaterial.objects.using(database).select_related('operation')))
    valid={op.name for op in operations}
    for b in points:
        seen=set()
        def add(kind,incoming,origin,destination,label):
            key=(kind,incoming,origin,destination)
            if key not in seen:
                seen.add(key)
                result[b.pk].append({'type':kind,'incoming':incoming,'origin':origin,'destination':destination,'label':label})
        for p in purchases:
            if p.item_id==b.item_id and p.location_id in (None,b.location_id):
                add('PO',True,p.supplier_id,b.location_id,'采购入库')
        for p in transfers:
            if p.item_id!=b.item_id:continue
            if p.location_id==b.location_id:
                add('DO',True,p.origin_id,p.location_id,'调拨入库')
            if p.origin_id==b.location_id:
                add('DO',False,p.origin_id,p.location_id,'调拨出库')
        for op in operations:
            if op.item_id==b.item_id and op.location_id==b.location_id:
                add('MO',True,op.name,b.location_id,'生产入库')
        for m in materials:
            if m.item_id!=b.item_id or m.operation_id not in valid:continue
            location=getattr(m,'location_id',None) or m.operation.location_id
            if location!=b.location_id:continue
            if (m.quantity or m.quantity_fixed or 0)>0:
                add('MO',True,m.operation_id,b.location_id,'生产入库')
            elif (m.quantity or m.quantity_fixed or 0)<0:
                add('MO',False,b.location_id,m.operation_id,'生产领料')
    return result
