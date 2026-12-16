"""Business mutations for disposable, real HTTP manufacturing regressions."""
import os
from datetime import timedelta

CASES = ['business-resource-l1', 'business-resource-l2', 'business-resource-l3',
         'business-increase', 'business-decrease', 'business-due',
         'business-insert', 'business-delete', 'business-material-delay',
         'business-locked-conflict']


def fetch(db, query, params=()):
    with db.cursor() as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()


def execute(db, query, params=()):
    with db.cursor() as cursor:
        cursor.execute(query, params)


def lock_fixture(db):
    assert db.info.dbname.startswith('ccapps_ga_http_')
    execute(db, "update execute_log set status='Canceled',finished=now(),processid=null where finished is null")
    # Lock one real executable work order; retain its parent and routing.
    reference = fetch(db, """select p.reference from operationplan p
      join operationplanresource r on r.operationplan_id=p.reference
      where p.status='proposed' and p.type in ('WO','MO')
      and not exists(select 1 from operationplan child where child.owner_id=p.reference)
      order by p.startdate,p.reference limit 1""")[0][0]
    execute(db, "update operationplan set status='confirmed' where reference=%s", [reference])
    for key, value in [('ga.time_limit_seconds','30'), ('ga.timeout_seconds','120'),
                       ('ga.material_mode','precheck'), ('cp.horizon_days','30')]:
        execute(db, """insert into common_parameter(name,value,lastmodified) values(%s,%s,now())
          on conflict(name) do update set value=excluded.value""", [key,value])


def prepare(db, case):
    assert db.info.dbname.startswith('ccapps_ga_http_')
    if case == 'business-combined':
        resource = prepare(db, 'business-resource-l3')
        order = prepare(db, 'business-due')
        material = prepare(db, 'business-material-delay')
        payload = dict(order['payload'], category='all',
                       resources=resource['payload']['resources'],
                       materials=material['payload']['materials'])
        return dict(order, payload=payload)
    order, qty, due = fetch(db, """select name,quantity,due from demand d where status='open'
      and not exists(select 1 from operationplan p where p.demand_id=d.name and p.status='confirmed')
      order by quantity desc,name limit 1""")[0]
    solver=os.environ.get('GA_BUSINESS_SUPPLY_SOLVER','fas')
    scheduler=os.environ.get('GA_BUSINESS_SCHEDULER','ga')
    payload = {'mode':'schedule', 'solver':solver, 'category':'order', 'level':'3'}
    if scheduler!='none':payload['scheduler']=scheduler
    direct_cp = scheduler=='cp' and os.environ.get('CP_DIRECT')=='1'
    if direct_cp:
        payload['solver']='cp';payload.pop('scheduler',None)
    expected = True
    if case.startswith('business-resource-') or case=='business-locked-conflict':
        firm = case=='business-locked-conflict'
        resource, start, end = fetch(db, """select r.resource_id,p.startdate,p.enddate
          from operationplan p join operationplanresource r on r.operationplan_id=p.reference
          where p.status=%s and p.enddate>p.startdate
          and (%s or not exists(select 1 from operationplanresource f
            join operationplan fp on fp.reference=f.operationplan_id
            where f.resource_id=r.resource_id and fp.status='confirmed'))
          order by p.startdate,p.reference limit 1""", ['confirmed' if firm else 'proposed',firm])[0]
        payload = {'mode':'schedule','solver':scheduler if scheduler!='none' else 'ga','category':'resource',
                   'level':'3' if firm else case[-1], 'resources':[{
                       'name':resource,'start':start.isoformat(),
                       'end':(end if firm else end+timedelta(minutes=20)).isoformat(),'capacity':0}]}
        expected = not firm
    elif case=='business-material-delay':
        item, location, reference, quantity, arrival = fetch(db, """select p.item_id,p.location_id,p.reference,p.quantity,p.enddate
          from operationplan p where p.type='PO' and p.quantity>0
          order by (p.status='confirmed') desc,p.item_id,p.reference limit 1""")[0]
        payload.update(category='material',materials=[{'name':item,'location':location,
                       'po':reference,'quantity':float(quantity),'arrival':(arrival+timedelta(days=1)).isoformat()}])
    else:
        action = 'change'
        change = {'name':order,'action':action}
        if case=='business-increase':change['quantity']=float(qty)+1
        elif case=='business-decrease':change['quantity']=float(qty)/2
        elif case=='business-due':change['due']=(due-timedelta(days=1)).isoformat()
        elif case in ('business-delete', 'business-locked-delete'):
            change['action']='delete'
            if case == 'business-locked-delete':
                reference = fetch(db, """update operationplan set status='confirmed'
                    where reference=(select reference from operationplan
                      where demand_id=%s and type='DLVR' order by reference limit 1)
                    returning reference""", [order])[0][0]
                expected = False
        elif case=='business-insert':
            new_order='RESCHEDULE_HTTP_URGENT'
            execute(db, """insert into demand(name,item_id,location_id,customer_id,operation_id,
              quantity,due,status,priority,lastmodified)
              select %s,item_id,location_id,customer_id,operation_id,1,due,'open',1,now()
              from demand where name=%s""", [new_order,order])
            change={'name':new_order,'action':'insert'}
            order=new_order
            if direct_cp:expected=False
        payload['orders']=[change]
    if os.environ.get('GA_BUSINESS_MODE')=='plan':
        payload.update(mode='plan',solver=solver)
        payload.pop('scheduler',None)
    if payload.get('solver') in ('fas','mrp') and not payload.get('scheduler'):
        payload.pop('level',None)
    previous_solver=fetch(db,"select value from common_parameter where name='plan.solver'")
    return {'payload':payload,'expected':expected,'order':order,
            'blocked_reference':reference if case=='business-locked-delete' else None,
            'previous_solver':previous_solver[0][0] if previous_solver else 'mrp'}


def check(db, case, context, before, after, terminal):
    success = terminal['status'] in ('Done', True)
    checks={'expected_outcome':success==context['expected']}
    parameters=dict(fetch(db,"select name,value from common_parameter where name in ('local.reschedule','local.one_shot','local.trigger_task','plan.solver')"))
    checks['one_shot_cleared']=(parameters.get('local.reschedule')=='0'
                                and parameters.get('local.one_shot')=='0'
                                and not parameters.get('local.trigger_task'))
    checks['default_planner_restored']=parameters.get('plan.solver')==context['previous_solver']
    if not context['expected']:
        checks['failed_plan_preserved']=before['graph']==after['graph']
        return checks
    checks.update(capacity_valid=after['audit']['capacity_passed'],
                  stock_valid=after['audit']['stock_passed'],
                  all_orders_covered=after['metrics']['open_orders']==after['metrics']['fully_covered_orders'])
    if os.environ.get('CP_DIRECT')=='1':
        # Scheduling must preserve covered orders; it cannot create supplies
        # for an unrelated demand that already lacked work orders on input.
        covered=lambda snapshot:{r[0] for r in snapshot['orders'] if float(r[3] or 0)+1e-6>=float(r[1])}
        checks.pop('all_orders_covered')
        checks['existing_order_coverage_preserved']=covered(before)<=covered(after)
        planned_before={r[0]:min(float(r[1]),float(r[3] or 0)) for r in before['orders']}
        checks['existing_partial_order_quantities_preserved']=all(
            float(r[3] or 0)+1e-6>=min(planned_before[r[0]],float(r[1]))
            for r in after['orders'] if r[0] in planned_before)
    outcome=terminal.get('local_outcome',{})
    checks['local_changes_applied']=bool(outcome.get('applied'))
    if case.startswith('business-resource-'):
        if context['payload'].get('mode')!='plan':
            checks['work_order_quantities_preserved']=before['signature']==after['signature']
        else:
            quantities = lambda snapshot: {
                row[0]: row[3] for row in snapshot['signature']
            }
            checks['work_order_quantities_preserved'] = (
                quantities(before) == quantities(after)
            )
            checks['existing_work_moved'] = before['dates'] != after['dates']
        checks['schedule_entry']=outcome.get('solver')==context['payload']['solver']
    else:
        solver=os.environ.get('GA_BUSINESS_SUPPLY_SOLVER','fas')
        scheduler=os.environ.get('GA_BUSINESS_SCHEDULER','ga')
        if os.environ.get('CP_DIRECT')=='1':
            checks['single_cp_stage']=outcome.get('solver')=='cp' and not outcome.get('scheduler')
        else:
            checks['supply_stage']=outcome.get('solver')==solver
            if scheduler!='none':checks['schedule_stage']=outcome.get('scheduler')==scheduler
        if case in ('business-material-delay', 'business-combined'):
            change=context['payload']['materials'][0]
            reference=change['po']
            checks['locked_dates_resources_unchanged']=(
                [r for r in before['fixed'] if r[0]!=reference]==
                [r for r in after['fixed'] if r[0]!=reference])
            actual=fetch(db,'select quantity,enddate from operationplan where reference=%s',[reference])
            checks['changed_receipt_saved']=(bool(actual) and float(actual[0][0])==change['quantity']
                                            and actual[0][1].isoformat()==change['arrival'])
        if case=='business-delete':
            checks['order_deleted']=not fetch(db,'select name from demand where name=%s',[context['order']])
            checks['no_orphan_delivery']=after['metrics']['open_orders']==before['metrics']['open_orders']-1
        elif case!='business-material-delay':
            actual=fetch(db,'select quantity,due,plannedquantity from demand where name=%s',[context['order']])
            checks['changed_order_covered']=bool(actual) and actual[0][2] is not None and actual[0][2]>=actual[0][0]
            requested=context['payload']['orders'][0]
            if 'quantity' in requested:checks['quantity_saved']=float(actual[0][0])==requested['quantity']
            if 'due' in requested:checks['due_saved']=actual[0][1].isoformat()==requested['due']
            if case == 'business-insert':
                before_plans = {row[0]: row for row in before['signature']}
                after_plans = {row[0]: row for row in after['signature']}
                checks['existing_plan_identity_quantity_preserved'] = all(
                    after_plans.get(reference) == signature
                    for reference, signature in before_plans.items()
                )
    return checks
