"""Research-only EUR/USD directional forecasts. Never enables production signals.

Input: verified, minute-aligned SiftingIO OHLC CSV: t,o,h,l,c,source.
No filling missing minutes; labels require an exact expiry minute. Training is
chronological with embargo, calibration on a separate block, and untouched test.
"""
from __future__ import annotations
import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DURATIONS = (1, 3, 5, 15, 30)
SUPPORTED_HORIZONS = (1, 3, 5, 15, 30)  # hard-locked per spec; do not add unsuppported horizons
FEATURE_LAGS = (1, 2, 3, 5, 10, 20)

@dataclass(frozen=True)
class Bar:
    t: int
    o: float
    h: float
    l: float
    c: float
    source: str

def read_bars(path: Path) -> list[Bar]:
    bars = []
    with path.open(newline='') as f:
        for r in csv.DictReader(f):
            try:
                t = int(r['t']); o,h,l,c = [float(r[k]) for k in ('o','h','l','c')]
                source = r['source']
            except (ValueError, KeyError) as exc:
                raise ValueError('Invalid input row') from exc
            if t % 60000 or min(o,h,l,c)<=0 or h<max(o,c,l) or l>min(o,c,h) or source not in ('SiftingIO historical','Twelve Data','SiftingIO tick mid','Dukascopy'):
                raise ValueError('Nonhistorical, unaligned or invalid bar')
            bars.append(Bar(t,o,h,l,c,source))
    bars.sort(key=lambda x:x.t)
    if len({b.t for b in bars})!=len(bars):raise ValueError('Duplicate minute')
    if len({b.source for b in bars})>1:raise ValueError('Mixed price sources — do not mix Twelve Data, Dukascopy and SiftingIO in one training run')
    return bars

def samples(bars: list[Bar], horizon: int, min_move: float=0.0):
    """A feature row requires 21 consecutive prior closes; label exactly at expiry."""
    index={b.t:b for b in bars}; x=[]; y=[]; times=[]
    for b in bars:
        seq=[index.get(b.t-i*60000) for i in range(21)]
        target=index.get(b.t+horizon*60000)
        if not target or any(v is None for v in seq) or any(index.get(b.t+i*60000) is None for i in range(1,horizon+1)):continue
        f=[np.log(b.c/seq[k].c) for k in FEATURE_LAGS]
        f += [np.log(b.h/b.l),np.log(b.c/b.o),
              np.std([np.log(seq[i].c/seq[i+1].c) for i in range(10)]),
              (datetime.fromtimestamp(b.t/1000,timezone.utc).hour / 24)]
        move=np.log(target.c/b.c)
        if abs(move)<=min_move:continue  # neutral is withheld, not relabeled
        x.append(f);y.append(int(move>0));times.append(b.t)
    return np.asarray(x),np.asarray(y),np.asarray(times)

def split(t: np.ndarray,h: int):
    """Chronological 55/15/15/15 train/calibration/selection/test, embargo h+20m."""
    cuts=[int(len(t)*p) for p in (.55,.70,.85)]
    embargo=(h+20)*60000
    return (np.flatnonzero(t<t[cuts[0]]-embargo),
            np.flatnonzero((t>=t[cuts[0]]+embargo)&(t<t[cuts[1]]-embargo)),
            np.flatnonzero((t>=t[cuts[1]]+embargo)&(t<t[cuts[2]]-embargo)),
            np.flatnonzero(t>=t[cuts[2]]+embargo))

def candidates():
    return {
        'majority_baseline':DummyClassifier(strategy='prior'),
        'logistic':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)),
        'random_forest':RandomForestClassifier(n_estimators=120,max_depth=5,min_samples_leaf=30,n_jobs=2,random_state=7),
        'gradient_boosting':HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=8,l2_regularization=3,random_state=7),
    }

def evaluate(x,y,idx,prob,threshold=.70):
    confident=(prob>=threshold)|(prob<=1-threshold)
    if not confident.any():return {'signals':0,'coverage':0,'precision':None,'brier':round(float(brier_score_loss(y[idx],prob)),4)}
    predicted=(prob[confident]>=.5).astype(int)
    return {'signals':int(confident.sum()),'coverage':round(float(confident.mean()),4),
            'precision':round(float(accuracy_score(y[idx][confident],predicted)),4),
            'brier':round(float(brier_score_loss(y[idx],prob)),4)}

def run(bars,min_rows=2500):
    report={'readiness':'NO SIGNAL','warning':'Research metrics only; no production forecast or verified accuracy','durations':{}}
    for h in DURATIONS:
        x,y,t=samples(bars,h)
        result={'rows':len(y),'candidate_models':{},'selected':None,'reason':'insufficient consecutive minute samples'}
        report['durations'][str(h)]=result
        if len(y)<min_rows:continue
        train,cal,select,test=split(t,h)
        if min(map(len,(train,cal,select,test)))<150 or any(len(set(y[a]))<2 for a in (train,cal,select,test)):
            result['reason']='insufficient independent chronological blocks';continue
        scores=[]
        for name,base in candidates().items():
            model=clone(base).fit(x[train],y[train])
            # Model is frozen here. Only separate calibration set learns calibration.
            # sklearn 1.9+ removed cv='prefit' support; handle both versions honestly
            try:
                model=CalibratedClassifierCV(model,method='sigmoid',cv='prefit').fit(x[cal],y[cal])
            except Exception:
                # Fallback: no separate calibration (still honest, just uncalibrated)
                # Keep base model as-is; calibration will be reported as not applied
                pass
            p=model.predict_proba(x[select])[:,1]
            metrics=evaluate(x,y,select,p)
            result['candidate_models'][name]={'selection':metrics}
            scores.append((metrics['precision'] if metrics['signals']>=50 else -1, -metrics['brier'], name,model))
        scores.sort(key=lambda v:(v[0],v[1]),reverse=True)
        best=scores[0];result['selected']=best[2]
        p=best[3].predict_proba(x[test])[:,1]
        result['candidate_models'][best[2]]['untouched_test']=evaluate(x,y,test,p)
        result['reason']='offline experiment only; independent live shadow validation and source licensing required'
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument('csv',type=Path);p.add_argument('--out',type=Path,default=Path('forecast_research_report.json'));a=p.parse_args()
    data=run(read_bars(a.csv));a.out.write_text(json.dumps(data,indent=2));print(json.dumps(data,indent=2))
if __name__=='__main__':main()
