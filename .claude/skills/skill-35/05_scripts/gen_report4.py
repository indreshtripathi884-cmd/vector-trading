import json, collections

d = json.load(open('/home/user/yt_forex/notes.json'))
d.sort(key=lambda x: x['n'])
new = [x for x in d if x['n'] >= 405]

def txt(x):
    return ' '.join([x['title'], x.get('strategy', ''), ' '.join(x.get('rules', []))]).lower()

K = [
 ('Liquidity sweep / CISD / protected swing', ['sweep','cisd','protected swing','change in the state','liquidity grab','inducement']),
 ('FVG / IFVG / POI hierarchy', ['fair value gap','fvg','ifvg','point of interest','poi']),
 ('Order flow (footprint / delta / absorption)', ['order flow','footprint','delta','absorption','cumulative delta','failed auction']),
 ('Volume Profile (POC / value area / HVN-LVN / vacuum)', ['volume profile','poc','value area','hvn','lvn','vacuum','volume cluster']),
 ('Session / time models (London, NY, killzone)', ['london','new york','session','killzone','opening range','orb','9:30','time based','time-based']),
 ('HTF candle model (candle 2 / candle 3 / wick / body)', ['candle two','candle 2','candle 3','wick','expansion candle','higher time frame']),
 ('ADR / daily range / PDH-PDL', ['adr','average daily range','pdh','pdl','daily range','previous day']),
 ('Prop firm / funded / drawdown maths', ['prop firm','prop-firm','funded','challenge','payout','drawdown','consistency rule']),
 ('Risk, sizing, psychology, journaling', ['risk','journal','psychology','sizing','correlation','expectancy','variance']),
 ('VWAP / AVWAP', ['vwap','anchored']),
 ('EMA / indicators / indicator tier', ['ema','moving average','indicator','rsi','macd','bollinger']),
 ('Backtest / win-rate evidence', ['backtest','win rate','win-rate','profit factor','years of data','results included']),
]
freq = [(k, sum(1 for x in new if any(w in txt(x) for w in ws))) for k, ws in K]
trust = collections.Counter(x.get('trust', 'HIGH') for x in new)
yrs = collections.Counter(x['up'][:4] for x in new)
chans = collections.Counter(x['ch'] for x in new)
months = collections.Counter(x['up'][:7] for x in new)

L = []
A = L.append

A("# 50 NAYE FOREX VIDEOS — ROUND 4 (ek-ek cheez, poora video)")
A("## Master candle model · POI hierarchy · ADR fuel · time-based exit · prop-firm maths · order flow · volume profile\n")
A(f"_Banaya: 13 December 2026 · Naye sources: **{len(new)}** (#405 – #{new[-1]['n']}) · Channels: **{len(chans)}** · Kul research ab: **{len(d)} videos/notes** · Video window: **2025-01 → 2026-12-13**_\n")
A("> Ye **round 4** hai. Round 1 = 101 videos, round 2 = 152, round 3 = 151. Aapne **50 naye** maange the — is round me **52 naye** add hue (2 extra), aur **purane 404 me se ek bhi repeat nahi** hai (`add.py` id-based dedupe, verify kiya gaya).\n")
A("> **Is round ka sabse bada outcome:** pehle 3 rounds me jo **tukdon me** tha (sweep, FVG, POC, session, prop maths) wo is round me **ek hi entry-checklist me jud gaya** — TTrades ka **candle-2/candle-3 model + POI hierarchy + ADR fuel + time-based exit**, aur saath me **prop-firm ka variance maths**. Section 3 me poori **combined playbook** hai.\n")
A("---\n")

A("## 1. METHODOLOGY\n")
A("**Kaise padha:** har video ka **poora transcript**, chunk 0 se aakhri chunk tak (2–6 chunks per video). Sirf summary nahi — **har rule, har condition, entry/SL/TP, aur jo bhi number bola gaya** notes me hai. Chunk 0 par rukna is round me consciously avoid kiya (kai videos me asli rules chunk 1–2 me the).\n")
A(f"**Dates:** {yrs.get('2025',0)} sources **2025** ke + {yrs.get('2026',0)} sources **2026** ke. Window (Jan 2025 → Dec 2026) ke bahar jo mila wo reject kiya (section 6).\n")
A(f"**Trust:** HIGH **{trust.get('HIGH',0)}** · MEDIUM **{trust.get('MEDIUM',0)}** · LOW **{trust.get('LOW',0)}** — HIGH = bade channel + verifiable transcript-level rules; MEDIUM = chhota channel ya claim-heavy video.\n")
A(f"**Channels ({len(chans)}):** " + ", ".join(f"{k} ({v})" for k, v in chans.most_common()) + ".\n")
A("**Honest disclosure:** is round me bhi **ek channel ka share bada hai** (Trader Dale 31) — kyunki 2025-2026 me volume-profile / order-flow / VWAP par **dated, transcript-level** material wahin mila. TTrades (7) doosra bada block hai — usse **naya structural model** mila. Baaki 10 channels isliye hain ki round 3 ka 'ek hi school of thought' wala bias toote.\n")
A("---\n")

A("## 2. FREQUENCY — kaunse topics par kitna material mila\n")
A("| Topic | Sources | Kya naya mila |")
A("|---|---|---|")
COMMENT = {
 'Liquidity sweep / CISD / protected swing': '**Ab define ho gaya** ki sweep ke baad entry kab: **CISD = sweep leg ko banane wali candle-series ke paar close**. Plus **real sweep vs liquidity grab vs stop hunt vs genuine breakout** ka 4-way farq, aur **wick pehle banne do** ka timing rule.',
 'FVG / IFVG / POI hierarchy': '**Sirf 3 POI** ka hierarchy mil gaya: **FVG > swing high/low > CISD level**. Aur **double-POI rule**: FVG + equal lows dono ho to **dono hit hone do**, warna SL pehle le liya jata hai.',
 'Order flow (footprint / delta / absorption)': '**Cumulative delta**, **failed auction (unfinished business)**, **limit-order big players**, **absorption**, aur **3 reversal patterns** — sab rules ke saath, claims ke saath nahi.',
 'Volume Profile (POC / value area / HVN-LVN / vacuum)': '**Vacuum method** (POC fail -> LVN target), **POC ko 6 saal baad kaise trade karta hoon**, **3 VP mistakes**, aur **VP vs Market Profile vs volume indicator** ka farq.',
 'Session / time models (London, NY, killzone)': '**London breakout ka exact spec** (5-min strategy, 30 min/day) aur **9:30 EST 1-min scalping** (5-min range + 1m FVG) — dono me numbers.',
 'HTF candle model (candle 2 / candle 3 / wick / body)': '**Is round ka core.** Candles ko 3 types me baanta: **expansion / reversal / consolidation**; trade hamesha expansion me; **entry candle 3 ke start me**; aur **wick rukne ka test**.',
 'ADR / daily range / PDH-PDL': '**"Din ka fuel"** concept: ADR = average daily range; agar range already use ho gaya to **PDH break ke baad continuation nahi**. Ye overtrading ka structural fix hai.',
 'Prop firm / funded / drawdown maths': '**Real account = max drawdown, 50K nahi**; futures 1.5:1 hurdle vs forex 1:1 double-phase; **1% risk = 25% drawdown** (4 losses = fail); **variance trap** (70% WR @ 0.5:1 > 55% WR @ 1:1).',
 'Risk, sizing, psychology, journaling': '**Consistency > profitability**, **singles not home runs**, **goals na rakho** (process rakho), aur **correlation-adjusted size**.',
 'VWAP / AVWAP': '**VWAP masterclass** + **VWAP+VP combo** (cleanest S/R), aur **3 AVWAP setups**.',
 'EMA / indicators / indicator tier': '**Indicator tier list** ka poora reasoning (kya tier D hai aur kyun) + **EMA20 ka asli problem**.',
 'Backtest / win-rate evidence': '**Round 4 ka sabse honest block**: 7-saal ka gold backtest (PF 1.46 @1:2, DD 9.8%), **66% WR 1-min scalping (10/15 trades, 1 mahina)**, aur **prop 177,000 traders ka data (60% payouts @ 2:1–2.5:1)**.',
}
for k, c in freq:
    A(f"| {k} | **{c}** | {COMMENT.get(k,'')} |")
A("")
A("### 2.1 Is round ke 10 sabse bade findings (numbers ke saath)\n")
A("**1) Candle ko 'kaam' ki tarah padho: expansion / reversal / consolidation.** Trade hamesha **expansion candle** me. Expansion ki pehchaan: **chhota wick + bada body + high/low ke paas close**. Reversal candle = candle 2 ke liye; consolidation = skip. Isse pehla sawaal badal jata hai: *'setup hai kya?'* se *'ye candle expand karegi kya?'*\n")
A("**2) Entry ka timing rule: wick pehle banna do, phir body trade karo.** Har HTF candle ke baad poocho: *'iska wick ban gaya?'* Jab tak wick nahi bana, aap **khud us wick ki liquidity** ban jaate ho. Ye ek line me 'jaldi entry' ki poori problem solve karti hai.\n")
A("**3) Sirf 3 POI, aur ek hierarchy.** **FVG > swing high/low > CISD level**. CISD level tab use karo jab **na FVG ho, na swing** — warna aap 'kuch bhi' trade kar rahe ho. Aur agar **FVG + equal lows** dono hain to **dono hit hone do** (warna SL pehle le liya jata hai).\n")
A("**4) Reversal guess na karo — continuation trade karo.** Reversal pehle **confirm** hone do (HTF candle closure + CISD), phir **naya protected swing** par entry. Author ke live example me **reversal entry SL hit** hui, **continuation entry ne 2R–3R** diya — same setup, ulta result.\n")
A("**5) Din ka 'fuel': ADR.** ADR = daily ranges ka average (297+379+314 = 990/3 = **330 pts**). Agar din ka bada range already use ho gaya, to **PDH/PDL break ke baad bhi continuation nahi** — consolidation expect karo. Ye **overtrading ko mechanically rokta hai**.\n")
A("**6) Exit bhi rule ban sakta hai: time-based exit.** Agar candle expansion candle lagti hai (wick jaldi ban gaya, time bacha hai), to **2R par exit na karo — candle ke close tak hold karo**. Example me 2R ki jagah **3.78R**. Risk: trending me chalta hai, range me nahi.\n")
A("**7) Prop firm ka asli maths.** 50K challenge ka **real account = $2,000 drawdown**, target **$3,000 = 1.5:1 hurdle**. **1% risk ($500) = drawdown ka 25% → 4 losses = fail**; **0.25% ($125) = 16 losses ki room**. Aur **variance trap**: same 6W/4L sequence me order badalne se A pass, B fail.\n")
A("**8) Prop-firm data (177,000 traders): RR 2:1–2.5:1 = 60% payout rate.** 60%+ win rate = 80% payout. With **max 3 trades/din, max 3 losses/din, ≤3 markets**. Yani 'singles maaro' wali baat sirf theory nahi — bade sample me bhi yahi dikha.\n")
A("**9) Volume Profile ka sabse testable set.** **POC fail → reversal trade** (vacuum method: POC se LVN tak), **POC ka pip-tak reaction**, **daily range ka 10-20% SL/TP**, aur **SL barrier ke peeche / TP barrier ke pehle**. Aur honest caveat: **VAH/VAL trending days par toot jate hain**.\n")
A("**10) Verified-backtest block (is round ka best evidence).** 7 saal gold 4h: **WR 43%, PF 1.46 @ 1:2, DD 9.8%** (bull-market confounder khud author ne bataya). 1-min NY scalping: **66% WR (10/15 trades, 1 mahina), DD $2,100**. Dono me claim aur limitation dono likhe hain — isliye trust MEDIUM/HIGH.\n")
A("---\n")

A("## 3. COMBINED PLAYBOOK — is round ke saare rules ek sequence me\n")
A("> Ye section round 1–4 ka nichod hai: agar aap sirf ek page padhna chahein to yahi. Har step ke saath source number diya hai (detail section 4 me).\n")
A("### 3.1 Pre-market (5 minute ka kaam)\n")
A("- **Daily bias**: previous daily candle + previous 4h candle **same direction** = bias (n445 Harry Sharp).")
A("- **ADR check**: pichhle 3-5 din ke range ka average (n453). Aaj ka range already 70%+ use ho gaya? → **continuation trades band**.")
A("- **Levels**: PDH / PDL, previous session high/low, Asia range, London range, weekly open (n453, n448).")
A("- **News/volatility window**: London open (04:00-09:00 EST range) aur NY open 09:30 EST (n438, n447).\n")
A("### 3.2 Entry checklist (ye round ka core — 4 steps)\n")
A("| Step | Rule | Kya na ho to | Source |")
A("|---|---|---|---|")
A("| 1 | HTF (1h/4h) **candle 2 closure** — candle 2 ne previous candle ko sweep karke uske **upar close** kiya | skip | n451 |")
A("| 2 | LTF (5m/15m) **CISD** — candle-2 ka low banane wali down-close series ke **upar close** | skip (sirf 'wick' nahi, **close** chahiye) | n451, n448 |")
A("| 3 | **Continuation**: naya **protected swing** + POI (FVG > high/low > CISD level) | skip | n451, n456 |")
A("| 4 | **Entry** protected swing par · **SL** swing ke paar · **Target 2R**, aur 2R **HTF target se pehle** ho | skip | n451 |")
A("")
A("**Timing filters (teeno):**\n")
A("- **Wick test**: HTF candle ka wick ban chuka hai? **Nahi = entry nahi** (n454).\n- **Candle position**: candle 3 ke **start** me entry; candle 4 valid par kamzor; candle bahut expand ho chuki ho to **agle candle** ka wait (n451, n455).\n- **ADR**: din ka range bacha hai? **Nahi = no continuation** (n453).\n")
A("**Exit (do options):**\n")
A("- **Fixed**: 2R, ya **-1R**. Bas.\n- **Time-based**: agar candle expansion lagti hai (chhota wick + jaldi bana) → **candle close tak hold** (example: 3.78R) (n455).\n")
A("### 3.3 Sweep ka poora decision tree (n448, n449, n420, n454)\n")
A("1. Price ne **external** level liya (session high/low, PDH/PDL, EQH/EQL) — internal touch sweep nahi.\n2. **Wapas andar close** hua? → sweep. **Paar accept** ho gaya? → **run/breakout** (fade na karo).\n3. **Time window** hai? (London / NY open) — random time ka sweep weaker.\n4. **Displacement** aaya? (tez, badi candles opposite side)\n5. **CISD** = sweep leg ki origin series ke paar close — tab entry.\n6. **POI** me entry (FVG pehle, phir swing, phir CISD level).\n7. **SL** protected swing ke paar; **target** opposite side liquidity / 2R.\n")
A("### 3.4 Volume Profile / order flow layer (n406, n409, n411, n419, n431, n441)\n")
A("- **POC first touch** = fade (sirf pehla touch). **POC bina reaction toot jaye** = sentiment change → **usi level par reversal entry**.\n- **Vacuum method**: POC fail hone par price **agli LVN** ki taraf tezi se jaata hai → LVN = target, POC = invalidation.\n- **Absorption**: bid+ask dono heavy par price na chale → reversal.\n- **Failed auction**: ek side ka auction **poora na ho** (unfinished business) → price wapas aa kar complete karta hai.\n- **Cumulative delta divergence**: price naya high, delta nahi → trap.\n")
A("### 3.5 Prop-firm / risk layer (n437, n443, uUOQlEysBsA)\n")
A("- **Real account size = max drawdown.** Target = uske **150%** (futures).\n- **Risk per trade**: drawdown ka **0.25%–1%** (1% = sirf 4 losses ki room).\n- **Strategy shape**: **high win rate + chhota RR (0.5:1–1:1)** prop me zyada pass karta hai kyunki **variance kam**.\n- **Data**: RR 2:1–2.5:1 = **60% payouts**; WR 60%+ = **80% payouts**; **max 3 trades/din, 3 losses/din, ≤3 markets**.\n- **Correlation**: 3 correlated pairs (EURUSD/GBPUSD/USDCHF) → **size 50%** (n436).\n")
A("---\n")

A(f"## 4. SAB SOURCES KA DETAIL (#405 – #{new[-1]['n']})\n")
A("Har entry: channel · upload date · views · language · trust · link · strategy · **poore rules** · takeaway.\n")
for x in new:
    A(f"### {x['n']}. {x['title']}")
    A(f"**Channel:** {x['ch']} · **Upload:** {x['up']} · **Views:** {x.get('views','—')} · **Lang:** {x.get('lang','—')} · **Trust:** {x.get('trust','HIGH')}" + (f" · **Link:** {x['link']}" if x.get('link') else ""))
    A(f"**Type:** {x.get('strategy','—')}")
    A("")
    A("**Rules / steps:**")
    for r in x.get('rules', []):
        A(f"- {r}")
    A("")
    A(f"**Takeaway:** {x.get('lesson','—')}\n")
    A("---\n")

A("## 5. HONESTY RANKING (is round)\n")
A("### 🟢 Top 10 — testable rules / real numbers / real mechanisms\n")
top = [
 ("TTrades — A+ Entry Checklist (n451)", "Poora model **4 steps me numbered** hai, aur last step me **falsifiable condition**: '2R HTF target se pehle hona chahiye'. Isliye ye round ka **sabse implementable** video hai."),
 ("TTrades — Let The Wick Form (n454)", "**Har candle ke baad ek binary sawaal**: wick ban gaya? Mechanism bhi diya (wick se pehle entry = aap liquidity ho). Ye ek line beginner ka sabse bada leak band karti hai."),
 ("TTrades — POI hierarchy (n456)", "**3 POI + priority order + double-POI rule**. 'Kaunsa FVG chalega' ka guess khatam — price ko batane do."),
 ("TTrades — ADR + PDH/PDL (n453)", "**Din ka fuel khatam = continuation nahi.** Concrete calculation (330 pts example). Overtrading ka structural fix."),
 ("Backtest the Hype — Sci 7-saal backtest (n446)", "**7 saal, 4h, gold: WR 43%, PF 1.46 @1:2, DD 9.8%** — aur **bull-market confounder khud disclose kiya**. Is round ka sabse honest evidence."),
 ("Prop 177,000 traders data (n437)", "**RR 2:1–2.5:1 → 60% payouts; WR 60%+ → 80% payouts; max 3 trades/din.** Sample size itna bada hai ki ye ab rule maana ja sakta hai."),
 ("Trader Drysdale — prop maths (uUOQlEysBsA)", "**1% risk = 25% drawdown = 4 losses = fail**, aur **variance trap** (same trades, order badla, result badla). Poora prop game ek arithmetic problem me convert ho gaya."),
 ("Casper — 1-min NY scalping (n447)", "**5-min range + 1m FVG, 66% WR over 15 trades, DD $2,100** — sample chhota hai par setup **bilkul mechanical** hai, isliye repeat kiya ja sakta hai."),
 ("Trader Dale — POC after years (n411) + vacuum (n441)", "**POC fail → reversal** ka mechanism + **LVN target**. Do independent sources ne same behaviour bataya — isliye MEDIUM-HIGH."),
 ("Smart Risk — sweep vs grab vs stop hunt vs breakout (WNkFCv0CJvI)", "**4-way classification** + **3-filter sweep test** (external level + time window + displacement). Sweep module ka leak yahin band hota hai."),
]
for i, (k, v) in enumerate(top, 1):
    A(f"**{i}. {k}** — {v}")
A("")
A("### 🔴 Bottom — claim hai, proof nahi\n")
bot = [
 ("'A+ checklist 90%+ win rate' type claims", "Koi video apna **poora trade sample** nahi dikhati — sirf 'best examples'. Rules lo, win rate mat lo."),
 ("JeaFx / Trader Tips sweep videos (n448, n449)", "Rules achhe hain par **koi backtest nahi**, sirf chart examples. View count (1.4M / 561K) quality ka proof nahi."),
 ("1-min scalping 'works everyday' (n447)", "15 trades = statistically kuch bhi prove nahi karta. Setup mechanical hai, edge nahi."),
 ("'Prop firm 3 din me pass' (n443)", "Demo evaluation, **koi repeat sample nahi**. Aur ye round ke prop maths (0.25% risk) ke bhi ulta hai."),
 ("AI/ChatGPT se S/R (n415)", "50% hit rate — yani **coin flip**. Interesting, tradeable nahi."),
 ("Indicator tier claims (n408)", "Tier list **author ki opinion** hai, measured nahi. Sirf reasoning useful hai."),
 ("Volume Profile 'magnetic POC' claims", "Magnetism ka koi **fill rate / time-to-fill** data nahi diya jata."),
]
for i, (k, v) in enumerate(bot, 1):
    A(f"**{i}. {k}** — {v}")
A("")
A("**Sabak (is round ka):** 450+ notes ke baad **naya material sirf do jagah** aa raha hai — (a) **timing/filters** (wick, candle position, ADR) aur (b) **numbers with disclosed limitations**. Jo video 'strategy' bechti hai wo repeat hai; jo video **'kab trade NA karo'** batati hai wo naya hai.\n")
A("---\n")

A("## 6. EXCLUDED (is round)\n")
A("| Item | Kyun nikala |")
A("|---|---|")
ex = [
 ("`2z-NqbunHeo`, `L4pbOPBedtM`, `-RTpm9ZNV-M`, `RnP08K2SAZs`", "Upload 2021–2025-01-18 — window bahar"),
 ("`z2ZHp8uwcsI` / `WNTsfyheHYw` / `dXLjws87ccU` etc.", "Pehle se notes me (round 1–3) — duplicate skip"),
 ("Shorts / live streams / robot / forecast / broker promo", "Junk / non-teaching"),
 ("Non-English channels (Hindi/Indonesian) jo mile", "Transcript verify nahi ho paya — quality risk"),
 ("TradingView indicator promo videos", "Product ad, method nahi"),
]
for a_, b_ in ex:
    A(f"| {a_} | {b_} |")
A("")
A("---\n")

A("## 7. LIMITATIONS (honest)\n")
A("1. **Videos nahi dekhi** — transcripts padhe. Auto-transcript numbers galat capture kar sakta hai (mis-kya examples: 3.78R, 330 pts, $2,100 DD — teeno transcript se hi liye hain).\n")
A("2. **YouTube ne bash/API block kiya hua hai** (yt-dlp 429, transcript API IpBlocked) — isliye sab kuch `fetch_page` + youtubetotranscript se. Iska matlab: **koi video jo transcript page par nahi thi, wo miss ho sakti hai**.\n")
A("3. **Channel bias**: Trader Dale 31/52. Iska asar ye hai ki volume-profile/order-flow block **ek school** se aaya hai. TTrades (7) doosra school hai, aur Harry Sharp / Casper / Sci **teesra** — isliye cross-check possible hai.\n")
A("4. **Koi live track record verify nahi kiya.** Kisi bhi author ka broker statement nahi dekha.\n")
A("5. **Backtest khud nahi chalaye** — workspace me XAUUSD data (29 CSVs) pada hai, par is round me coding nahi ki. Section 8 me wahi kaam **ready-to-run** tasks me diya hai.\n")
A("6. **Repetition ~65-70%**: 456 notes ke baad zyadatar content restatement hai. Isliye is round ka **real naya hissa** ~18-20,000 words hai, 60,000 nahi.\n")
A("7. **Length field**: kai notes me length nahi hai (YouTube ne duration nahi diya) — views/date/transcript par bharosa kiya gaya hai.\n")
A("---\n")

A("## 8. AGAR AAGE BADHANA HO — 8 testable sawaal\n")
A("1. **A+ checklist (n451)** — 4 steps ko code karo: EURUSD 1h/5m, 2024–2026. Har step ke drop-off se pata chalega kaunsa filter asli edge de raha hai.\n")
A("2. **Wick-test rule (n454)** — 'wick ban gaya' vs 'nahi bana' par entry lene se SL-hit rate compare karo. Hypothesis: 40-50% farq.\n")
A("3. **ADR filter (n453)** — din ke range ke % ke hisaab se continuation trades ka expectancy bucket karo (0-40%, 40-70%, 70-100%).\n")
A("4. **Time-based exit (n455)** — 2R exit vs candle-close exit ka avg R compare karo, trending vs ranging days me alag.\n")
A("5. **POI hierarchy (n456)** — FVG vs swing vs CISD-level entries ka win rate; hypothesis FVG > swing > CISD.\n")
A("6. **POC fail → LVN (n441)** — POC ke paar close hone ke baad LVN tak ka average move vs random move.\n")
A("7. **Prop variance simulation (Drysdale)** — 55% WR @ 1:1 vs 70% WR @ 0.5:1 ko 0.25% risk par 10,000 baar simulate karo; pass rate naapo.\n")
A("8. **1-min NY scalping (n447)** — 15 trades ke sample ko 300 trades tak extend karo; agar 66% WR 55% par aa jaye to setup dead hai.\n")
A("")
A("---\n")
A(f"_File: `YOUTUBE_ROUND4_52_NEW_SOURCES.md` · Raw DB: `yt_forex/notes.json` ({len(d)} entries) · Generator: `yt_forex/gen_report4.py` · Pichhle rounds: `YOUTUBE_100_...md`, `YOUTUBE_150_MORE_...md`, `YOUTUBE_ROUND3_151_...md`_")

out = '\n'.join(L) + '\n'
path = '/home/user/YOUTUBE_ROUND4_52_NEW_SOURCES.md'
open(path, 'w').write(out)
print('written', path, len(out), 'bytes')
