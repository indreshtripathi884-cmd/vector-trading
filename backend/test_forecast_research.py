from forecast_research import Bar, samples, split, run

def fixture(n=300):
    return [Bar(i*60000,1.08,1.081,1.079,1.08+i*.000001,'SiftingIO historical') for i in range(n)]

def test_missing_minute_blocks_features_and_labels():
    bars=fixture();bars.pop(100);x,y,t=samples(bars,5)
    assert not any(100*60000 <= z <= 120*60000 for z in t)
    assert not any(95*60000 <= z <= 99*60000 for z in t)

def test_embargo_prevents_overlap():
    _,_,t=samples(fixture(5000),10)
    a,b,c,d=split(t,10)
    assert t[a[-1]]+10*60000<t[b[0]]
    assert t[b[-1]]+10*60000<t[c[0]]
    assert t[c[-1]]+10*60000<t[d[0]]

def test_small_history_refuses_signal():
    r=run(fixture(100));assert r['readiness']=='NO SIGNAL'
    assert all(v['selected'] is None for v in r['durations'].values())
