from datetime import datetime,timezone
import pytest
from biquote_feed import FeedError,parse_quote,parse_closed_bars

NOW=datetime(2026,12,10,11,46,tzinfo=timezone.utc)

def test_fresh_indicative_quote():
    q=parse_quote({'symbol':'EURUSD','timestamp':'2026-12-10T11:45:59Z','bid':1.08673,'ask':1.08678,'stale':False,'marketState':'open','source':'ScoreCM.com'},'EURUSD',NOW)
    assert q['indicative'] is True and q['spread']>0 and q['bid']<q['mid']<q['ask']

def test_stale_and_closed_quotes_rejected():
    q={'symbol':'EURUSD','timestamp':'2026-12-10T11:44:00Z','bid':1.08,'ask':1.09,'stale':False,'marketState':'open'}
    with pytest.raises(FeedError):parse_quote(q,'EURUSD',NOW)
    q['timestamp']='2026-12-10T11:45:59Z';q['marketState']='closed'
    with pytest.raises(FeedError):parse_quote(q,'EURUSD',NOW)

def test_open_bar_is_excluded():
    bars=parse_closed_bars({'symbol':'EURUSD','interval':'1m','bars':[{'openTime':'2026-12-10T11:46:00Z','open':1,'high':1,'low':1,'close':1,'isOpen':True},{'openTime':'2026-12-10T11:45:00Z','open':1,'high':1.2,'low':.9,'close':1.1,'isOpen':False}]},'EURUSD')
    assert len(bars)==1 and bars[0]['source']=='biquote:EURUSD'
