"""Read-only, independent checks of saved capacity and finite stock ledgers."""
from collections import defaultdict
from datetime import datetime, timedelta


def audit(connection):
    def fetch(query):
        with connection.cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchall()

    resources={r[0]:r[1:] for r in fetch("""select name,type,coalesce(constrained,true),maximum,maximum_calendar_id,available_id
      from resource where not exists(select 1 from resource child where child.owner_id=resource.name)""")}
    loads=fetch("""select r.resource_id,p.reference,p.startdate,p.enddate,abs(r.quantity),p.plan
      from operationplanresource r join operationplan p on p.reference=r.operationplan_id
      where r.quantity<>0 and p.enddate>p.startdate""")
    events=defaultdict(lambda:defaultdict(float))
    for name,reference,start,end,quantity,plan in loads:
        if name not in resources or resources[name][0]=='infinite' or not resources[name][1]:continue
        spans=[(start,end)]
        for a,b in (plan or {}).get('interruptions',[]):
            a=datetime.fromisoformat(a);b=datetime.fromisoformat(b)
            if a.tzinfo is None:a=a.replace(tzinfo=start.tzinfo)
            if b.tzinfo is None:b=b.replace(tzinfo=start.tzinfo)
            split=[]
            for left,right in spans:
                if b<=left or a>=right:split.append((left,right))
                else:
                    if left<a:split.append((left,min(right,a)))
                    if b<right:split.append((max(left,b),right))
            spans=split
        for a,b in spans:
            if b>a:events[name][a]+=float(quantity);events[name][b]-=float(quantity)
    defaults=dict(fetch('select name,defaultvalue from calendar'))
    buckets=defaultdict(list)
    for row in fetch('''select calendar_id,startdate,enddate,priority,value,monday,tuesday,wednesday,thursday,friday,saturday,sunday,starttime,endtime,id from calendarbucket'''):
        buckets[row[0]].append(row[1:])
    def intervals(name,start,end):
        result=[]
        for left,right,priority,value,*tail in buckets[name]:
            right=right or end
            if right<=start or left>=end:continue
            days=tail[:7];a,b,identity=tail[7:]
            begin=(a.hour*3600+a.minute*60+a.second) if a else 0
            finish=(b.hour*3600+b.minute*60+b.second+1) if b else 86400
            day=max(left,start).replace(hour=0,minute=0,second=0,microsecond=0)
            limit=min(right,end)
            while day<limit:
                if days[day.weekday()]:
                    x=max(left,start,day+timedelta(seconds=begin));y=min(right,end,day+timedelta(seconds=finish))
                    if y>x:result.append((x,y,priority,identity,float(value)))
                day+=timedelta(days=1)
        return result
    violations=[];total=0
    for name,changes in events.items():
        kind,constrained,maximum,capacity_calendar,available=resources[name]
        start=min(changes);end=max(changes)
        capacity=intervals(capacity_calendar,start,end) if capacity_calendar else []
        availability=intervals(available,start,end) if available else []
        boundaries=set(changes)
        for a,b,*_ in capacity+availability:boundaries.update([a,b])
        def value(calendar,records,date,fallback):
            active=[r for r in records if r[0]<=date<r[1]]
            return min(active,key=lambda r:(r[2],r[3]))[4] if active else float(defaults.get(calendar,fallback))
        used=0;ordered=sorted(boundaries)
        for index,date in enumerate(ordered[:-1]):
            used+=changes.get(date,0)
            cap=value(capacity_calendar,capacity,date,maximum or 0) if capacity_calendar else float(maximum or 0)
            if available and value(available,availability,date,1)<=0:cap=0
            if used>cap+1e-5:
                total+=1
                if len(violations)<30:violations.append({'resource':name,'start':date,'end':ordered[index+1],'load':round(used,8),'capacity':cap})
    stock=fetch("""with events as (
      select m.item_id,m.location_id,m.flowdate,sum(m.quantity) qty
      from operationplanmaterial m join operationplan p on p.reference=m.operationplan_id
      where p.type<>'STCK' group by m.item_id,m.location_id,m.flowdate),
      balances as(select e.item_id,e.location_id,e.flowdate,coalesce(b.onhand,0)+
        sum(e.qty) over(partition by e.item_id,e.location_id order by e.flowdate) stock
      from events e left join buffer b on b.item_id=e.item_id and b.location_id=e.location_id
      where coalesce(b.type,'default')<>'infinite')
      select item_id,location_id,min(stock) from balances group by item_id,location_id having min(stock)<-0.00001""")
    return {'checked_resources':len(events),'capacity_violation_intervals':total,
        'capacity_examples':violations,'finite_stock_violations':stock,
        'capacity_passed':total==0,'stock_passed':not stock}
