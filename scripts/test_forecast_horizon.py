#!/usr/bin/env python3
"""Native forecast horizon boundary regression; no database reads or writes."""
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def check(days,width):
    from datetime import datetime,timedelta
    import ccAPPS as c
    now=datetime(2026,11,23)
    c.settings.current=now
    calendar=c.calendar(name='HORIZON_TEST',default=0)
    for n in range(-width,days+width*2,width):
        c.bucket(calendar=calendar,start=now+timedelta(days=n),end=now+timedelta(days=n+width),value=n+width+1)
    forecast=c.demand_forecast(name='HORIZON_TEST',item=c.item(name='ITEM'),location=c.location(name='LOCATION'),
        customer=c.customer(name='CUSTOMER'),calendar=calendar,horizon_future=days,horizon_history=width,methods='manual')
    future=[b for b in forecast.buckets if b.end>now]
    end=now+timedelta(days=days)
    assert len(future)==(days+width-1)//width,[(b.start,b.end) for b in future]
    assert all(b.start<end for b in future)
    assert future[-1].end>=end
    print(f'PASS horizon={days}, bucket_days={width}, buckets={len(future)}')


if __name__=='__main__':
    if len(sys.argv)>1:check(int(sys.argv[1]),int(sys.argv[2]))
    else:
        env=dict(os.environ)
        env['LD_LIBRARY_PATH']=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib')+':'+env.get('LD_LIBRARY_PATH','')
        for days,width in [(7,1),(15,1),(30,1),(365,1),(14,7),(15,7)]:
            subprocess.run([sys.executable,__file__,str(days),str(width)],env=env,check=True)
