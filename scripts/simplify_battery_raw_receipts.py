"""Remove the battery demo's raw-material staging hop, preserving stock."""


def simplify(connection):
    source, destination = '暂存仓1', '线边库'
    with connection.cursor() as cursor:
        cursor.execute('select name from location where name in (%s,%s)', [source,destination])
        locations={row[0] for row in cursor.fetchall()}
        if source not in locations:return {'already_simplified':True}
        if destination not in locations:raise ValueError('缺少实际收货地点：'+destination)
        cursor.execute("""select count(*) from operationplan where type<>'STCK' and status<>'proposed'
            and (location_id=%s or origin_id=%s or destination_id=%s)""",[source,source,source])
        if cursor.fetchone()[0]:raise ValueError('暂存仓有已确认单据，不能自动移除')
        cursor.execute('select item_id,onhand from buffer where location_id=%s order by item_id',[source])
        stock=cursor.fetchall()
        # These are calculated suggestions; regenerate them after changing
        # supply paths. Confirmed business documents remain inputs.
        predicate="status='proposed' or (type='STCK' and location_id=%s)"
        for table in ['operationplanmaterial','operationplanresource']:
            cursor.execute('delete from '+table+' where operationplan_id in (select reference from operationplan where '+predicate+')',[source])
        cursor.execute('delete from operationplan where '+predicate,[source])
        for item,quantity in stock:
            cursor.execute('update buffer set onhand=coalesce(onhand,0)+%s,lastmodified=now() where item_id=%s and location_id=%s',[quantity,item,destination])
            if cursor.rowcount:
                cursor.execute('delete from buffer where item_id=%s and location_id=%s',[item,source])
            else:
                cursor.execute('update buffer set location_id=%s,lastmodified=now() where item_id=%s and location_id=%s',[destination,item,source])
        cursor.execute('update itemsupplier set location_id=%s,lastmodified=now() where location_id=%s',[destination,source])
        suppliers=cursor.rowcount
        cursor.execute('delete from itemdistribution where origin_id=%s and location_id=%s',[source,destination])
        paths=cursor.rowcount
        cursor.execute('delete from location where name=%s',[source])
        return {'stock_points_moved':len(stock),'supplier_paths_moved':suppliers,'transfer_paths_removed':paths,
                'stock_preserved':[(item,str(quantity)) for item,quantity in stock]}
