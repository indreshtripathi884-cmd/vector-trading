import json, collections

d = json.load(open('/home/user/yt_forex/notes.json'))
d.sort(key=lambda x: x['n'])
new = [x for x in d if x['n'] >= 254]

def txt(x):
    return ' '.join([x['title'], x.get('strategy', ''), ' '.join(x.get('rules', []))]).lower()

K = [
 ('Liquidity sweep (sweep / turtle soup / stop-hunt / Judas)', ['sweep','turtle soup','stop hunt','liquidity grab','judas']),
 ('FVG / IFVG (imbalance entries)', ['fair value gap','fvg','ifvg','inversion']),
 ('Order flow (footprint / delta / absorption)', ['order flow','footprint','delta','absorption']),
 ('Volume Profile (POC / value area / HVN-LVN)', ['volume profile','poc','value area','hvn','lvn']),
 ('AMD + session & time models', ['amd','accumulation','session','killzone','orb','opening range','judas','london','new york']),
 ('EMA / moving averages', ['ema','moving average']),
 ('Risk / psychology / journaling', ['risk','journal','psychology','drawdown','prop firm','correlation']),
 ('OB / breaker / mitigation', ['order block','breaker','mitigation']),
 ('VWAP / AVWAP', ['vwap']),
 ('EQH/EQL + OB combo', ['equal high','equal low','eqh','eql']),
]
freq = [(k, sum(1 for x in new if any(w in txt(x) for w in ws))) for k, ws in K]
trust = collections.Counter(x.get('trust', 'HIGH') for x in new)
yrs = collections.Counter(x['up'][:4] for x in new)
chans = collections.Counter(x['ch'] for x in new)
nonyt = [x for x in new if 'link' in x]

L = []
A = L.append
A("# 150+ AUR FOREX VIDEOS — ROUND 3")
A("## EQH/EQL+OB · Liquidity sweep · Order flow · VWAP · Volume Profile · EMA — aur jo naya mila\n")
A(f"_Banaya: 13 December 2026 · Naye sources: **{len(new)}** (#254 – #404) · Channels/sources: **{len(chans)}** · Kul research: **{len(d)} notes_ · Window: **2025-07 → 2026-12-13**_\n")
A("> Ye round 3 hai. Round 1 = 101 videos (`YOUTUBE_100_...md`), round 2 = 152 videos (`YOUTUBE_150_MORE_...md`). Is round me user ki priority ke hisaab se **EQH+EQL+OB, liquidity sweep, order flow, VWAP, Volume Profile, EMA** par focus kiya gaya — aur jaise-jaise depth mili, pata chala ki **iny me se zyadatar ke peeche ek hi engine hai: volume-at-price + aggression (order flow)**, aur SMC vocabulary usi engine ka naam-antaran hai.\n")
A("---\n")

A("## 1. METHODOLOGY (aur is round ka ek bada structural change)\n")
A("**Same method:** har video ka watch page ka **pehla chunk** fetch — title, channel, exact upload date, length, views, auto-transcript. Comments feed (chunk 1+) ignore.\n")
A("**Naya is round:** YouTube ne is round me kaafi jagah **transcript block** kar diya (sirf chapters + description milte hain). Jab YouTube block karta tha, to **primary site ka full transcript** use kiya — Trader Dale ki website har video ka poora transcript publish karti hai. Isi wajah se is round me **51 sources non-YouTube** hain (trader-dale.com transcripts, audacity.capital guide, ICT wiki index, Reddit backtest post).\n")
A(f"**Dates:** {yrs.get('2025',0)} sources 2025 ke + {yrs.get('2026',0)} sources 2026 ke. Window ke bahar wale reject kar diye (list section 6).\n")
A(f"**Trust:** HIGH **{trust.get('HIGH',0)}** · MEDIUM **{trust.get('MEDIUM',0)}** · LOW **{trust.get('LOW',0)}** · RED **{trust.get('RED',0)}**\n")
A("**Honest disclosure:** is round me **ek channel ka share bahut bada hai** (Trader Dale ~42 entries) — kyunki wahi ek jagah thi jahan se 2026 ka **poora, dated, transcript-level** volume profile + order flow curriculum mila. Ye coverage ka bias hai, quality ka nahi — section 5 me iska asar bataya gaya hai.\n")
A("---\n")

A("## 2. FREQUENCY — aapke 6 priority topics par kitna material mila\n")
A("| Priority topic | Sources | Kya mila |")
A("|---|---|---|")
COMMENT = {
 'Liquidity sweep (sweep / turtle soup / stop-hunt / Judas)': '**Sabse zyada depth.** Naya, actionable: **sweep vs RUN** ka farq, **4-step CISD model** (sweep → CISD → displacement FVG → IFVG inverse + CISD close), aur Judas Swing ke 2 types.',
 'FVG / IFVG (imbalance entries)': 'Ab FVG "kaunsa" par clarity: **size (bada better) + stacked + volume cluster confluence**; entry **pehli candle ke high/low** par; **spent-level** rule.',
 'Order flow (footprint / delta / absorption)': 'Poora quantified set mila: **imbalance = diagonal 3x**, **absorption = bid+ask dono heavy par price na chale**, **trapped traders**, **delta divergence**, **min trade size filter 30-35 lots**, aur **bina bid/ask** wala HVN version (forex-friendly).',
 'Volume Profile (POC / value area / HVN-LVN)': '**Sabse practical block.** Daily POC first-touch fade + **fixed SL/TP = daily range ka 10-20%**; **naked POC**; **POC fail → reversal trade**; **4 shapes (D/P/B/thin) valid 50%-close rules**; **SL barrier ke peeche, TP barrier ke pehle**.',
 'AMD + session & time models': '**Internal → external alternation** + **Initial Balance** + NY agenda; AMD webinar level par mila (lekin framework roop me).',
 'EMA / moving averages': 'Is round me **EMA par naya verify-able material kam** mila — jo mila wo purane rounds + VWAP/volume ke saath hi meaningful tha (9/21 cross, 20 EMA slope). Isliye EMA ko standalone edge na maano.',
 'Risk / psychology / journaling': '**Concrete, testable:** same-risk-per-trade maths (3 wins + 2 losses = net loss), **correlated 3 trades = 50% size**, **risk kabhi winning streak me na badhao**, **20-trade challenge**, **MFE journaling**, news ka red vs monster classification.',
 'OB / breaker / mitigation': 'Is round me OB ka role **level** se **barrier** ki taraf shift hua (SL/TP placement me). Naya: **defensive PD arrays (BPR/BOLO)**.',
 'VWAP / AVWAP': '**Anchor recipes** mil gayi: prominent swing point / rotation ki last candle / week ka start; aur **VWAP ko kitna develop hone dena chahiye** (daily 5h, weekly 2 din, monthly 10 din, yearly 2 mahine).',
 'EQH/EQL + OB combo': '**Spec mil gayi:** 5-10 pip tolerance, sweep + MSS + FVG + 50% CE, aur equal highs/lows ko **liquidity** samjho (target), entry nahi.',
}
for k, c in freq:
    A(f"| {k} | **{c}** | {COMMENT.get(k,'')} |")
A("")
A("### 2.1 Is round ke 7 sabse bade findings\n")
A("**1) Sweep ka asli farq: sweep vs RUN.** (Solomon King) **Sweep** = wick se liquidity li aur price **wapas range me** aa gaya → fade/reversal. **RUN** = price us level ke **paar accept** ho gaya → continuation. Yahi ek distinction poore liquidity module ka sabse bada leak fix karta hai — kyunki dono cases me chart same dikhta hai jab tak close nahi hota.\n")
A("**2) Sweep ka 4-step mechanical model mil gaya (Trader Dale, Mar 2026).** (1) **liquidity sweep** (easy highs/lows) (2) **CISD** = jahan se manipulation leg shuru hui (3) **displacement FVG** (4) **FVG ko inverse + CISD ke upar close** → entry **CISD retest**, **SL CISD leg ke 50% ke paar**, **target 2R → 2.7R**, TF **15m**, timing **open ke 60-90 min**, din me **ek** setup. Aur hard rule: **in 4 me se ek bhi missing = no trade**. Ye poore round ka sabse clean rules-based model hai.\n")
A("**3) Volume Profile ne concrete numbers de diye.** (a) daily POC ka **first touch** fade, **sirf pehla** (b) SL/TP = **average daily range ka 10-20%** (EURUSD ~80 pips → 8-16 pips, middle 12) (c) **POC bina reaction ke toot jaye = sentiment change → usi level par reversal trade** (d) **POC par pip-tak reaction** aam hai (e) **profile shapes**: D = balance, P = buyers, B = sellers, thin = trend — par **P valid sirf jab close daily range ke 50% ke upar ho, B valid sirf 50% ke neeche**. (f) **SL barrier ke PEECHHE, TP barrier ke PEHLE** — ek line me poora risk model.\n")
A("**4) Order flow quantify ho gaya — aur forex par bhi usable ban gaya.** Imbalance = **diagonal 3x** (16 vs 50, 33 vs 141). Absorption = **bid aur ask dono par unusually heavy volume par price na chale**. Trapped traders = **2-3 stacked imbalances high ke paas, phir price fail**. Aur sabse useful: **HVN (2-3 nodes side-by-side) ko bid/ask data ke bina bhi trade kiya ja sakta hai** — matlab spot forex traders ke liye bhi rasta hai. Silver lining ke saath limitation bhi: **futures centralized hain (same data sabko), forex decentralized** — isliye footprint forex par utna bharosemand nahi.\n")
A("**5) EMA/VWAP ke saath ek chhupa hua time-filter mila.** VWAP ke levels **reset hote hi unreliable** hote hain: **daily 5 ghante, weekly 2 din, monthly 10 din, yearly 2 mahine** wait karo. Aur AVWAP ka anchor decision-tree ban gaya: **most prominent swing point / rotation ki last candle (trend ki pehli candle) / week ka start**.\n")
A("**6) Risk management me 3 naye binary rules.** (a) **correlated trades** (EURUSD + GBPUSD + USDCHF ya XAUUSD + USDJPY) → **size 50%** (table: EURUSD-USDCHF **-94**, AUDUSD-USDCAD **-76**) (b) **risk kabhi winning streak me na badhao** — sideways equity par badhao (c) **excessive drawdown me trading band nahi — size 50%** karo, warna recovery miss ho jati hai. Aur (d) **fixed lot = silent killer**: 3 wins + 2 losses par bhi din loss me khatam ($290 vs $900).\n")
A("**7) Journaling ab method ban gayi, motivation nahi.** Teen testable cheezein: **MFE track karo** (1:1 par close kiya par trade 1:7 gaya = MFE 7), **100-trade split-tests** (author ka data: high-volume extension **75% WR vs 40%**, external structure **75% vs 54%**), aur **20-Trade Challenge** (20 lagataar trades bilkul plan ke hisaab se, P&L ignore). Saath me **optimal RR ka data point: 1.75R @ 62% WR**, aur **>3R unprofitable**.\n")
A("---\n")

A("## 3. AAPKE 6 PRIORITY TOPICS — poore rules, ek jagah\n")
A("### 3.1 EQH / EQL + Order Block\n")
A("- **EQH/EQL ka matlab**: do ya zyada highs/lows **same price par** (tolerance ~**5-10 pips** intraday) → wahan **resting stops** hain → ye **liquidity target** hai, entry nahi.\n- **Valid combo**: **EQH/EQL sweep + MSS/CHoCH + FVG (ya OB) + 50% CE (consequent encroachment)** — chaar me se 3 minimum.\n- **Entry**: FVG/OB ka **beginning** (poora zone nahi), ya OB ka **50%**; SL structure ke paar; target **opposite EQH/EQL** ya next liquidity.\n- **Kyun OB > FVG (kabhi-kabhi)**: OB ka zone **bada** hota hai (poora candle high-low) isliye entry price ka buffer milta hai; FVG patla hota hai aur aksar wick se miss ho jata hai.\n- **Kya avoid karein**: single equal high (sweep nahi, sirf touch), bina displacement ke sweep, aur **OB jo pehle tap ho chuka** (mitigated OB one-time use hai).\n")
A("### 3.2 Liquidity sweep — complete checklist\n")
A("| Step | Rule | Source |\n|---|---|---|\n| 1 | Sweep **easy/external** highs/lows (multiple levels = better) | Trader Dale, Solomon King |\n| 2 | **CISD** mark karo (jahan se manipulation leg shuru hui) | Trader Dale |\n| 3 | **Displacement + FVG** us direction me | sab |\n| 4 | **FVG inverse + CISD ke paar close** | Trader Dale |\n| 5 | Entry: **CISD retest** (ya FVG ka beginning) | Trader Dale |\n| 6 | SL: **CISD leg ke 50% ke paar** | Trader Dale |\n| 7 | Target: **2R minimum, 2.7R** agar aage liquidity ho | Trader Dale, Bennett |\n| 8 | **Sweep vs RUN** check: wapas andar = fade, accept = continuation | Solomon King |\n| 9 | **Time**: open ke 60-90 min; din me **1** setup; 15m TF | Trader Dale |\n| 10 | **Inducement** (fake liquidity) ke baad hi asli entry | ICT/Solomon |\n")
A("### 3.3 Order flow — 4 confirmations + 1 filter\n")
A("1. **Absorption** — bid aur ask dono par **unusually heavy** volume, par price move na kare (average 100 contracts vs 500-1000). Sabse reliable reversal confirmation.\n2. **Trapped traders** — 2-3 **stacked imbalances (3x diagonal)** high ke paas → price fail → opposite entry.\n3. **Delta divergence** — price bearish candle par delta **positive** (ya ulta) = trap.\n4. **Big orders** — S/R par **single large print** (100-600 contracts); long ke liye **bid** par better.\n5. **Filter**: **minimum trade size 30-35 lots (EURUSD)** — noise khatam.\n")
A("**Golden rule**: *order flow signal **sirf** strong S/R zone ke andar matter karta hai* — chart par kahin bhi dikhe to noise hai.\n")
A("### 3.4 VWAP — kab, kahan, kaunsa\n")
A("- **Development time (bharosa kab)**: daily **5 ghante** · weekly **2 din** · monthly **10 din** · yearly **2 mahine**.\n- **Anchor (3 recipes)**: (a) **sabse prominent swing point** ki candle (b) **rotation ki last candle = trend ki pehli candle** (c) **week ki pehli candle**.\n- **Use**: trend me **pullback entry**; VWAP ke upar = support, neeche = resistance (**role flip follow karo**); **rotation me VWAP setups skip**.\n- **Stack**: swing + daily + weekly + session VWAP ek hi price par = strongest confluence (round 2 ka n215).\n")
A("### 3.5 Volume Profile — jo actually testable hai\n")
A("- **Level**: heavy volume zone / volume cluster ka **beginning** (poora zone nahi).\n- **Setup A (intraday beginner)**: daily POC ka **first touch** fade; **SL/TP = daily range ka 10-20%** (12 pips EURUSD).\n- **Setup B (trend)**: trend ke andar **heaviest cluster** → pullback par continuation; **spent levels skip**.\n- **Setup C (accumulation)**: **rotation (heavy volume) + strong trend** → cluster ke beginning par **first touch**, confirmation optional.\n- **Setup D (naked POC)**: pichhle session ka untested POC = magnet; **HTF trend ki direction me** retest par entry.\n- **Fail-handling**: POC/level **bina reaction** toot gaya → **usi level par reversal trade** (limit order pehle se).\n- **SL/TP rule**: **SL barrier (heavy volume zone) ke far edge ke paar**, **TP pehli barrier ke beginning par**. Barrier fail = trade khatam.\n- **Shapes**: D (balance, ~70% time) · P (buyers, valid sirf 50% ke upar close) · B (sellers, valid sirf 50% ke neeche) · thin (aggressive trend).\n- **Level age**: ~**1 mahina** tak valid; usse purane sirf agar **weekly POC** jaisa strong ho.\n- **Reality check**: VP levels **probability zones** hain — **trending days par VAH/VAL clean toot jate hain**; isliye pehle **day type (rotation vs trend)** decide karo.\n")
A("### 3.6 EMA / moving averages\n")
A("- Is round me EMA par naya strong material kam mila — jo hai wo **purane rounds** me hai: **9 EMA momentum rail**, **9/21 cross + VWAP bias**, **20 EMA + 30° slope + 4-candle separation** (scalping), aur gold par **EMA+RSI 2026 ka PF 1.03** (yani standalone edge ~zero, sirf overlap me 1.86).\n- **Isliye honest verdict**: EMA ko **filter/context** maano, **signal** nahi. Jab EMA ka signal volume-based level (VP cluster / HVN / VWAP) ke saath align ho, tabhi tradeable.\n")
A("---\n")

A("## 4. SAB SOURCES KA DETAIL (#254 – #404)\n")
A("Har entry: channel · date · length · views · language · trust · strategy · rules · takeaway.\n")
for x in new:
    A(f"### {x['n']}. {x['title']}")
    extra = f" · **Link:** {x['link']}" if x.get('link') else ""
    A(f"**Channel:** {x['ch']} · **Upload:** {x['up']} · **Length:** {x.get('len','—')} · **Views:** {x.get('views','—')} · **Lang:** {x.get('lang','—')} · **Trust:** {x.get('trust','HIGH')}{extra}")
    A(f"**Type:** {x.get('strategy','—')}")
    A("")
    A("**Rules / steps:**")
    for r in x.get('rules', []):
        A(f"- {r}")
    A("")
    A(f"**Takeaway:** {x.get('lesson','—')}\n")
    A("---\n")

A("## 5. HONESTY RANKING (is round)\n")
A("### 🟢 Top 8 — real rules, real numbers, ya real mechanisms\n")
top = [
 ("Solomon King — sweep vs RUN (n265)", "Ek distinction jo poore liquidity module ka leak fix karta hai, aur **time-based liquidity** ko alag category banata hai. Numbers nahi, par mechanism saaf."),
 ("Trader Dale — CISD 4-step sweep model (n362)", "Poora model **checklist** ban gaya: sweep → CISD → displacement FVG → IFVG inverse + CISD close → CISD retest, SL 50% ke paar, 2-2.7R, 15m, open ke 60-90 min. 'Ek bhi missing = no trade' — is round ka best rules-based model."),
 ("Trader Dale — POC first touch + 12-pip SL/TP (n394)", "**Pehli baar ek beginner setup me volatility-relative SL/TP formula** mila (daily range ka 10-20%). Saath me honest line: 'long run profitable, short term inconsistent'."),
 ("Trader Dale — SL/TP one rule (n371)", "**SL barrier ke peeche, TP barrier ke pehle** — ek line ka universal risk model. Aur 'barrier fail = trade over' (no averaging)."),
 ("Trader Dale — 6 order flow mistakes (n396)", "Bid/ask ka **sahi** matlab (bid par passive buyer bhi), order flow swing me nahi, aur **top 6% prop traders sirf ek market trade karte hain** — ye data point beginner ke liye sabse zyada valuable hai."),
 ("Trader Dale — correlated trades (n379)", "Concrete correlation table (-94, -76) + **3 correlated = 50% size** ka binary rule. Ye woh gap hai jo 'achhi strategy par bhi drawdown' deta hai."),
 ("Trader Dale — risk increase/decrease (n390)", "**Winning streak me risk na badhao**, **excessive drawdown me 50% size par chalu rakho** — behaviour rules jo backtest me nahi dikhte par account banate hain."),
 ("Audacity Capital — naked POC guide (n361)", "**Naked POC** ka poora spec (previous session ka untested POC, HTF trend ke saath retest, 2-3 ATR proximity) + honest caveat: **VAH/VAL trending days par toot jate hain**."),
]
for i,(k,v) in enumerate(top,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("### 🔴 Bottom — claim hai, proof nahi\n")
bot = [
 ("Sully's Advice — S&D full guide (n265/153)", "Video ne transcript block kar diya — framework chapters se banaya. Comment me 66% WR @ 1:1 ka claim **commenter ka hai, video ka nahi**."),
 ("'Naked POC / VP magnetic' claims", "VP guides ye claim karte hain par koi **sample size, period ya cost model** nahi deta. Isliye n-361 me sirf **rules** liye, numbers nahi."),
 ("Trader Dale — POC reversal 'surprise hoga kitni baar kaam karta hai'", "**Koi backtest nahi** — sirf chart examples. Method testable hai, claim nahi."),
 ("Prop-firm marketing videos (is round ke bahar rakhe)", "Is round me intentionally kam dekhe — round 2 me 5 videos cover ho chuki hain (32.65% pass rate, 1.5:1 hurdle)."),
]
for i,(k,v) in enumerate(bot,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("**Sabak (is round ka):** is round me sabse zyada value **un videos me thi jinme numbers nahi, *rules* the** — kyunki rules testable hote hain. Jo videos win-rate claim karti hain par cost model nahi deti, unse kuch nahi mila.\n")
A("---\n")

A("## 6. EXCLUDED (is round)\n")
A("| Item | Kyun nikala |")
A("|---|---|")
ex = [
 ("`2z-NqbunHeo` Trading Geek S&D", "Upload 2022-09-28 — window bahar"),
 ("`L4pbOPBedtM` Norfolk FX S&D", "Upload 2021-05-14 — window bahar"),
 ("`-RTpm9ZNV-M` Matt Donlevey S&D", "Upload 2023-05-25 — window bahar"),
 ("`RnP08K2SAZs`", "Upload 2025-01-18 — pre-window"),
 ("`z2ZHp8uwcsI` / `WNTsfyheHYw`", "Pehle se notes me (n153, n265) — duplicate skip"),
 ("thevwap.com", "Article site, koi video nahi"),
 ("Binomo / Quotex / robot / forecast / live-stream / Shorts", "Junk / promo / non-teaching"),
]
for a_,b_ in ex:
    A(f"| {a_} | {b_} |")
A("")
A("Poore rejects `yt_forex/excluded.txt` me hain.\n")
A("---\n")

A("## 7. LIMITATIONS (honest)\n")
A("1. **Videos nahi dekhi** — transcripts/chapters padhe. Auto-transcript numbers galat capture kar sakta hai.\n2. **YouTube ne is round me kaafi transcripts block kiye** — un videos ke liye chapters + description + site transcript use kiya (n59 me maine khud note kiya hai ki cheezein chapters se bani hain).\n3. **Channel bias**: Trader Dale ka share ~42 entries — matlab is round ka volume/order flow block **ek hi school of thought** se aaya hai. Cross-check ke liye n265 (Solomon), n361 (Audacity) aur round-2 ke independent backtests (n200, n222, n224) padho.\n4. **Koi live track record verify nahi kiya.**\n5. **Backtest khud nahi chalaye** — workspace me XAUUSD data hai (29 CSVs) par is round me coding nahi ki.\n6. **Repetition high hai**: 400+ notes ke baad ~55-60% content restatement hai. Naya material ab sirf **numbers** aur **edge-case rules** me aa raha hai.\n")
A("---\n")
A("## 8. AGAR AAGE BADHANA HO — 6 testable sawaal\n")
A("1. **Sweep vs RUN classifier** — 100 historical sweeps par: wick-out-close-in vs close-out ka next-20-candle distribution compare karo.\n2. **CISD 4-step model** (n362) — poora mechanical hai, seedha code ho sakta hai. EURUSD 15m, 2025-2026.\n3. **POC first touch + 12-pip SL/TP** (n394) — XAUUSD par repeat: kya 10-20% daily range ka formula hold karta hai?\n4. **Correlation-adjusted sizing** (n379) — 3 correlated trades ko 50% size par le kar drawdown distribution compare karo.\n5. **Naked POC** (n361) — fill rate aur average time-to-fill naapo (guide kehta hai 'hafton tak unfilled').\n6. **HVN 2-3 nodes** (n383) — bid/ask data ke bina forex par: reaction probability vs random level.\n")
A("")
A("---\n")
A("_File: `YOUTUBE_150_MORE_PART3_...md` · Raw: `yt_forex/notes.json` (" + str(len(d)) + " entries) · Excluded: `yt_forex/excluded.txt` · Generator: `yt_forex/gen_report3.py`_")

out = '\n'.join(L) + '\n'
path = '/home/user/YOUTUBE_ROUND3_151_SOURCES_STRATEGY_ANALYSIS.md'
open(path, 'w').write(out)
print('written', path, len(out), 'bytes')
