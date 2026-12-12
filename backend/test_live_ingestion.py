from live_ingestion import parse_tick, observation


def test_accepts_fresh_spread_and_builds_minute_observation():
    now=1796904001000
    tick=parse_tick({'f':'tick','class':'fx','s':'EURUSD','t':now-1000,'b':1.17,'a':1.1702},0,now)
    assert tick and tick.mid==1.1701
    row=observation(tick)
    assert row['p_minute']%60000==0 and row['p_count']==1
    assert row['p_first']==row['p_last']==now-1000


def test_rejects_stale_duplicate_crossed_and_wrong_pair():
    now=1796904001000
    raw={'f':'tick','class':'fx','s':'EURUSD','t':now-1000,'b':1.17,'a':1.1702}
    assert parse_tick(raw,now-1000,now) is None
    assert parse_tick({**raw,'t':now-40000},0,now) is None
    assert parse_tick({**raw,'a':1.16},0,now) is None
    assert parse_tick({**raw,'s':'GBPUSD'},0,now) is None
