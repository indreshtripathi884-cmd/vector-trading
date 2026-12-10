from pattern_memory import Candle,pattern_memory,wilson_lower

def test_four_is_not_confidence():
    b=[Candle(i*60000,1.1,1.101,1.099,1.1+(i%5)*.0001,'approved') for i in range(70)]
    rows=pattern_memory(b,b[-1].t)
    assert rows and all(x['signal']=='NO SIGNAL' for x in rows)
    assert any(x['candidate_four_plus'] for x in rows)
    assert wilson_lower(4,4)<.8

def test_gaps_excluded():
    b=[Candle(i*60000,1.1,1.101,1.099,1.1+i*.00001,'approved') for i in (0,1,3,4)]
    r=pattern_memory(b,b[-1].t)
    assert sum(x['occurrences'] for x in r if x['duration_min']==1)==0

def test_mixed_source_refused():
    b=[Candle(i*60000,1.1,1.101,1.099,1.1,'source'+str(i)) for i in range(2)]
    try:pattern_memory(b,60000)
    except ValueError:pass
    else:assert False
