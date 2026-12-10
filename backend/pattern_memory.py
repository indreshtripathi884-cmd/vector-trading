"""Research-only 30-day EUR/USD pattern memory, NOT a live signal engine.
Input must be independently approved for ML training; never mixes data sources.
"""
from dataclasses import dataclass
from math import sqrt
from datetime import datetime,timezone
from collections import defaultdict

DURATIONS=(1,2,3,4,5,10)

@dataclass(frozen=True)
class Candle:
    t:int; o:float; h:float; l:float; c:float; source:str

def wilson_lower(wins:int,total:int,z:float=1.96)->float:
    if total==0:return 0.0
    p=wins/total; a=z*z/total
    return (p+a/2-z*sqrt((p*(1-p)+a/4)/total))/(1+a)

def signature(previous:Candle,current:Candle):
    """Deterministic coarse context; never uses future prices."""
    spread=max(current.h-current.l,1e-9)
    body=abs(current.c-current.o)/spread
    upper=(current.h-max(current.o,current.c))/spread
    lower=(min(current.o,current.c)-current.l)/spread
    shape=('doji' if body<.12 else 'hammer' if lower>.55 and upper<.18
           else 'shooting_star' if upper>.55 and lower<.18 else 'body')
    engulf=('bull_engulf' if previous.c<previous.o and current.c>current.o and current.o<=previous.c and current.c>=previous.o
            else 'bear_engulf' if previous.c>previous.o and current.c<current.o and current.o>=previous.c and current.c<=previous.o else 'none')
    hour=datetime.fromtimestamp(current.t/1000,timezone.utc).hour
    session='asia' if hour<7 else 'london' if hour<13 else 'overlap' if hour<17 else 'ny'
    return (shape,engulf,'up' if current.c>current.o else 'down' if current.c<current.o else 'flat',session)

def pattern_memory(bars:list[Candle],as_of_ms:int,lookback_days:int=30):
    """Retrospective counts; 4 appearances only flag a candidate, never confidence."""
    if not 1<=lookback_days<=30:raise ValueError('lookback 1..30 days')
    t0=as_of_ms-lookback_days*86400000
    series=sorted((b for b in bars if t0<=b.t<=as_of_ms),key=lambda b:b.t)
    if len({b.t for b in series})!=len(series):raise ValueError('duplicate minute')
    if len({b.source for b in series})>1:raise ValueError('mixed price sources')
    for b in series:
        if b.t%60000 or min(b.o,b.h,b.l,b.c)<=0 or b.h<max(b.o,b.c,b.l) or b.l>min(b.o,b.c,b.h):raise ValueError('invalid bar')
    by_time={b.t:b for b in series}; counts=defaultdict(lambda:{'up':0,'down':0,'flat':0,'examples':[]})
    for i,b in enumerate(series):
        previous=by_time.get(b.t-60000)
        if not previous:continue
        sig=signature(previous,b)
        for h in DURATIONS:
            if any(b.t+j*60000 not in by_time for j in range(1,h+1)):continue
            future=by_time[b.t+h*60000]
            direction='up' if future.c>b.c else 'down' if future.c<b.c else 'flat'
            key=(sig,h)
            counts[key][direction]+=1
            counts[key]['examples'].append(b.t)
    output=[]
    for (sig,h),v in counts.items():
        # Non-overlapping examples remove inflated counts from adjacent minutes.
        selected=[]
        for t in v['examples']:
            if not selected or t-selected[-1]>=h*60000:selected.append(t)
        n=len(v['examples']);best=max(('up','down'),key=lambda k:v[k]);lower=wilson_lower(v[best],n)
        output.append({'signature':sig,'duration_min':h,'occurrences':n,'independent_occurrences':len(selected),
                       'up':v['up'],'down':v['down'],'flat':v['flat'],
                       'candidate_four_plus':len(selected)>=4,
                       'research_only_wilson_lower':round(lower,4),
                       'signal':'NO SIGNAL'})
    return sorted(output,key=lambda r:(r['duration_min'],r['signature']))
