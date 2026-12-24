from decimal import Decimal
from datetime import date, datetime
from sqlalchemy import inspect

def row(obj):
    if obj is None: return None
    out={}
    for c in inspect(obj).mapper.column_attrs:
        v=getattr(obj,c.key)
        if isinstance(v,Decimal): v=str(v)
        elif isinstance(v,(date,datetime)): v=v.isoformat()
        out[c.key]=v
    return out

def rows(objs): return [row(o) for o in objs]

def invoice(obj, lines=True):
    d=row(obj)
    if lines: d["lines"]=[row(l) for l in obj.lines]
    return d

def journal(obj):
    d=row(obj); d["lines"]=[row(l) for l in obj.lines]; return d

def payment(obj):
    d=row(obj); d["allocations"]=[row(a) for a in obj.allocations]; return d

def clean(v):
    if isinstance(v,Decimal): return str(v)
    if isinstance(v,(date,datetime)): return v.isoformat()
    if isinstance(v,dict): return {k:clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)): return [clean(x) for x in v]
    return v
