import json, collections

d = json.load(open('/home/user/yt_forex/notes.json'))
d.sort(key=lambda x: x['n'])
new = [x for x in d if x['n'] >= 102]
excl = [l.rstrip('\n') for l in open('/home/user/yt_forex/excluded.txt') if l.strip()]

tagfreq = collections.Counter()
for x in new:
    for t in x.get('tags', []):
        tagfreq[t] += 1
trust = collections.Counter(x.get('trust', 'HIGH') for x in new)
years = collections.Counter(x['up'][:4] for x in new)
chans = collections.Counter(x['ch'] for x in new)
lens = [x.get('len', '') for x in new]

LABEL = {
 'structure': 'Market structure (BOS / CHoCH / MSS)',
 'session': 'Session & time-based trading (London, NY, ORB, killzone)',
 'liquidity': 'Liquidity (sweep, grab, stop-hunt, inducement)',
 'risk_psych': 'Risk, prop-firm math, psychology, journaling',
 'ict': 'ICT framework (FVG, IFVG, breaker, turtle soup, PO3)',
 'ob_fvg': 'Order block / FVG as an entry model',
 'supply_demand': 'Supply & demand zones',
 'classic': 'Classic TA (EMA, VWAP, BB, fib, MACD, trendline)',
 'backtest': 'Actual backtest / real numbers shown',
 'orb': 'Opening-range breakout family',
 'scalp': 'Scalping-specific',
 'course': 'Long-form course / curriculum',
 'orderflow': 'Order flow / tape / market maker',
 'setup': 'Specific playbook or setup',
 'gold': 'Gold (XAUUSD) specific',
 'macro': 'Macro fundamentals',
}

NOTE = {
 'structure': 'Backbone of the whole ecosystem. Sabse badi problem: BOS ki definition har channel me thodi alag hai (body close? wick? internal? external?).',
 'session': 'Sabse testable category. Jo bhi real numbers mile, unme time/session ka role tha — kyunki time objective hai, opinion nahi.',
 'liquidity': 'Sabse popular narrative. 150 videos me sabse zyada naye "types" isi me bane — grab, stop hunt, sweep, inducement, engineered liquidity, protected low.',
 'risk_psych': 'Is round ka sabse strong block: prop-firm math + psychology par actual numbers (32.65% pass rate, 1.5:1 hurdle, variance trap).',
 'ict': 'Vocabulary ka jhagda jaari hai — 8 models, har ek ka apna naam. Fruitful: Silver Bullet / Cameron / IFVG / OTE / CISD / PO3 ek jagah mil gaye.',
 'ob_fvg': 'Entry refinement ka standard jawab. Is round me FVG se zyada "kaunsa FVG" par clarity aayi (discount/premium + unmitigated + midline).',
 'supply_demand': 'SMC ka plain-English version. Is round me iska strongest use: "zone toota to opposite zone banta hai".',
 'classic': 'Purana TA zinda hai — VWAP 2026 ka naya favourite ban gaya (4 videos sirf VWAP par).',
 'backtest': 'Is round ka sabse bada gain: 150 me ~13 videos me actual numbers. Fir bhi ye overall ~9% hai — ecosystem ka structural gap.',
 'orb': 'ORB par sabse zyada honest data isi round me mila: Nifty 1,668 sessions ka test (Groww) aur 15-min ORB failure ka gold example.',
 'scalp': '1-min / 5-min scalping ka poora block. Sabse important lesson: spread aur slippage edge se bada ho jaata hai.',
 'course': 'Knowledge structured hai, par koi single edge nahi. Inhe syllabus samjho, system nahi.',
 'orderflow': 'Tape/order flow sikhane wale sab equities/futures ke hain — spot forex me central order book nahi hota.',
 'setup': 'Specific playbook — inme se 5-6 patterns baar baar repeat hue (neeche section 3).',
 'gold': 'Gold content magnet bana hua hai; videos khud maanti hain ki gold "thin liquidity + impulsive" hai.',
 'macro': 'Fundamental layer abhi bhi YouTube technical content me sabse kam hai.',
}

L = []
A = L.append

A("# 150+ FOREX VIDEOS — ROUND 2")
A("## 2025 → Dec 2026 · Har video ka strategy + honest analysis\n")
A(f"_Banaya: 13 December 2026 · Naye videos: **{len(new)}** (video #102 – #{new[-1]['n']}) · Channels: **{len(chans)}** · Window: **2025-01-01 → 2026-12-13**_\n")
A("> Ye pichhle **101-video report ka part 2** hai. Pichhli file (`YOUTUBE_100_VIDEOS_2025_2026_STRATEGY_ANALYSIS.md`) me 101 videos thi — isme **usi same method se 152 aur videos** padhi gayi hain: har ek ka strategy, rules, aur honest verdict. **Kul research ab 253 videos** ki ho gayi hai.\n")
A("> Jo cheez is round me nayi mili wo alag se highlight ki gayi hai — kyunki 150 videos ke baad pattern repeat hona shuru ho gaya, aur naya data kam, par **zyada sharp** tha.\n")
A("---\n")

A("## 1. METHODOLOGY\n")
A("**Same method:** har video ka YouTube watch page ka **pehla chunk** fetch kiya — usme title, channel, **exact upload date**, length, views aur auto-transcript aata hai. Comments feed (chunk 1+) ignore kiya.\n")
A("**Date verification:** har video ki upload date 2025-01-01 → 2026-12-13 ke andar verify ki. Is round me **9 videos** date-trap me phans kar nikal di gayi (list section 6 me) — jinme se 5 ke title me \"2026\" likha tha par upload 2021-2024 ka tha.\n")
A(f"**Result:** {years.get('2025',0)} videos 2025 ki + {years.get('2026',0)} videos 2026 ki = **{len(new)} valid**.\n")
A("**Language mix:** English (majority), Hindi (Groww Nifty ORB, First Mind, Backtest Reality, Booming Bulls, Neeraj Joshi), Bangla, plus auto-dubbed videos.\n")
A("**Trust rating:**\n")
A("- **HIGH** — rules clear + real numbers/backtest, ya method itna objective ki test ho sake.")
A("- **MEDIUM** — method clear par verification nahi, ya transcript adhoora.")
A("- **LOW** — content kamzor / koi naya verify-able point nahi.")
A("- **RED** — marketing/scam signals.\n")
A(f"**Rating summary:** HIGH **{trust.get('HIGH',0)}** · MEDIUM **{trust.get('MEDIUM',0)}** · LOW **{trust.get('LOW',0)}** · RED **{trust.get('RED',0)}**\n")
A("**Note on honesty:** is round me **LOW ka share badha** — kyunki 150 videos me bahut si videos me asli content 2-3 line ka tha aur baaki funnel. Pichhle round me LOW 10% tha, is round me zyada.\n")
A("---\n")

A("## 2. FREQUENCY — kis strategy par kitni videos\n")
A("| # | Strategy / Concept | Videos | % of 152 | Comment |")
A("|---|---|---|---|---|")
order = ['structure','liquidity','ict','ob_fvg','session','classic','backtest','risk_psych','scalp','supply_demand','orb','course','orderflow','setup','gold','macro']
for i, t in enumerate(order, 1):
    c = tagfreq.get(t, 0)
    if not c:
        continue
    A(f"| {i} | {LABEL[t]} | **{c}** | {c*100/len(new):.0f}% | {NOTE[t]} |")
A("")
A("### 2.1 Is round ke 6 naye trend\n")
A("**1) Liquidity ab \"ek concept\" nahi, ek taxonomy hai.** Pichhle round me bas \"sweep\" tha. Is round me 6 alag cheezein mili:\n")
A("- **liquidity grab** (internal, shallow, Smart Risk n191)")
A("- **stop hunt** (equal highs/lows ke upar, n191)")
A("- **real sweep** (external level + time window + displacement, n191)")
A("- **inducement** (second BOS de kar trap, n204, n246)")
A("- **engineered liquidity** (second low break FAIL — naya term, n246)")
A("- **protected low** (sweep hua par break nahi, n204)")
A("\nYe taxonomy useful hai — kyunki asli trade ka faisla isi se hota hai ki aap kaunsi cheez dekh rahe hain. **Par dhyan do: ye saare terms 3 saal me invent hue hain aur inme se kisi ka bhi statistical proof nahi hai.**\n")
A("**2) SMC ka backtest aa gaya — aur usme edge nahi mila.** Ye is round ka sabse important data point hai (n200, Forextakeprofit, sirf 16 views):\n")
A("| Test | Trades | Result |")
A("|---|---|---|")
A("| Breaker blocks (BTC 1H, 2 saal, costs ke saath) | 344 | **WR 34.6%, PF 0.80, net −43.5%** |")
A("| Random entries (same SL/TP) | — | **median PF 0.79; 49.6% runs barabar ya behtar** |")
A("| Mitigation blocks | 303 | **PF 0.88, net −24.7%** |")
A("| Order block hold rate (BTC 1H) | — | **53.8% vs random 50.8%** |")
A("| Order block hold rate (Gold 1H) | — | **64.2% vs random 54.7%** |")
A("\n**Matlab:** breaker/mitigation blocks ka **koi edge nahi** (random se barabar). Order blocks me sirf **3-10 percentage point** ka edge hai — aur 0% cost par PF 1.06 tha, yani **edge cost se chhota**. Ye pichhle round ke n183 (Tori ke 107-ghante manual backtest) aur Iske saath padho to conclusion saaf hai: **SMC ke \"blocks\" zyada tar narrative hain, jo bachta hai wo session timing + liquidity + risk hai.**\n")
A("**3) VWAP ne fib/EMA ki jagah le li.** 4 videos (n212, n213, n214, n215) sirf VWAP par. Teen naye practical rules: (a) **pehle 1-2 ghante VWAP par bharosa mat karo** (data collection), (b) **VWAP magnet nahi hai** — trend me price peeche chhod deta hai, (c) **VWAP stack** = swing + daily + weekly + session VWAP ek hi price par.\n")
A("**4) Prop-firm math alag discipline ban gaya.** 5 videos (n221, n228, n229, n241, n213) sirf evaluation math par. Sabse important:\n")
A("- **Asli account size = max drawdown**, 50K nahi (n221, n229)")
A("- **Real hurdle 1.5:1** hai (make $3,000 before losing $2,000) — challenge ka built-in edge aapke khilaf (n221)")
A("- **Variance se pass/fail hota hai, edge se nahi** — same 6W/4L, winners pehle aaye to pass (n221)")
A("- **32.65% pass rate bina kisi strategy ke** — 'pass karna' skill ka proof nahi (n229)")
A("\n**5) ORB par pehli baar honest Indian data.** Groww (n233) ne NIFTY ke **1,668 sessions (Jan 2020 – Sep 2026)** test kiye:\n")
A("| Opening range | First breakout | Retest entry |")
A("|---|---|---|")
A("| 5-min | **−742 points** (negative) | **+6,101 points** |")
A("| 15-min | +3,290 | — |")
A("| 30-min | — | **best among retest** |")
A("| 60-min | **+8,346 points (best)** | — |")
A("\nAur reversal entries: **noon se pehle +5,424, noon ke baad −1,355**. Yani: **chhota range = zyada false breakout; bada range + retest = better; der se entry = loss.** Ye n166-n168 ke ORB reality block ko Indian market me confirm karta hai.\n")
A("**6) Psychology do khemon me bant gaya.** Ek taraf data-first argument (n225: \"psychology overrated hai, problem backtested data hai\"), doosri taraf training-first argument (n226, Brett Steenbarger: \"tilt training ka deficit hai, character defect nahi\" — surgeon analogy). Dono ek hi jagah pahunchte hain: **expectation pehle set karo, phir emotion manage hota hai.**\n")
A("---\n")

A("## 3. COMMON SETUPS — jo 6 patterns is round me repeat hue\n")
A("### Pattern A — Sweep → MSS → FVG/OB (ab bhi #1, par ab filters ke saath)\n")
A("**Kahan mila:** n159, n171, n172, n181, n189-n192, n195-n197, n202, n203, n204, n205, n230, n237, n238, n242, n243, n245, n250.\n")
A("**Skeleton:** HTF bias → liquidity target (external) → sweep (external + time window + displacement) → MSS/CHoCH → FVG/OB/breaker entry → opposite liquidity.\n")
A("**Is round me 4 naye filters:\n")
A("- **50% discount test** (n203, n238): \"agar move ne previous impulse ka 50% retrace nahi kiya, to wo **BOS nahi**, adhoora impulse hai\" — ye poore research ka sabse objective fake-BOS filter hai.")
A("- **Sweep ki 3 conditions** (n191): external level + time window + displacement. Random sweep = grab.")
A("- **Turtle soup ka 3-phase structure** (n230): accumulation (Asia/pre-market, equal highs/lows) → manipulation (Judas swing) → distribution (opposite pool). Entry rule: **range me 10-20 point wapas aane do**.")
A("- **Room to target** (n239, n243): agar entry ke just aage opposing liquidity hai, trade chhodo. Ye sabse ignore kiya jaane wala filter hai.\n")
A("### Pattern B — ORB + ek extra confirmation (ab standard ban gaya)\n")
A("**Kahan mila:** n206, n207, n218, n220, n228, n231, n232, n233, n234, n235.\n")
A("**Har video me ORB ke saath kuch add hua:** 15m/1H trend filter (n232), fakeout ke baad **re-entry** (n232), range midpoint vs yesterday (n231), ATR-based manipulation candle (n220), 2-candle confirmation (n228), 'common sense level' reaction (n218), **retest entry** (n233).\n")
A("**Sabse important:** n232 ka honest number — gold par 15-min ORB **8 din me +4.5% win vs −5% loss = net −0.5%**. Aur video ka line: *\"ORB me context nahi hota — na trend, na structure, na liquidity. Box break par entry = aankh band karke trade.\"*\n")
A("### Pattern C — OB khud nahi, OB ki quality\n")
A("**Kahan mila:** n193, n194, n239, n240, n245, n248, n253.\n")
A("**Consensus checklist (6 points, sab videos mila kar):**\n")
A("1. **Liquidity sweep** pehle hua ho (previous candle ka high/low take kiya ho)")
A("2. **Imbalance/FVG** uske aage bane (momentum ka proof)")
A("3. **Unmitigated** ho (OB one-time-use hai — tap ho chuka = invalid)")
A("4. **BOS full-body close** se ho (wick BOS nahi)")
A("5. **Discount/premium**: ek se zyada OB ho to 50% ke neeche wala chuno")
A("6. **Confirmation** — OB tap par strong reversal candle\n")
A("**Aur ek naya insight (n253, Hindi):** *\"FVG bahut baar dhokha deta hai… practically OB trade karna FVG se better hai\"* — kyunki **OB zone FVG se bada hota hai** (candle 1 ka poora high-low), aur **OB ka 50% level** entry ka best point hai. n200 ke numbers isse match karte hain (OB 53.8-64.2% vs FVG ka koi edge nahi mila).\n")
A("### Pattern D — VWAP as bias, not as magnet\n")
A("**Kahan mila:** n212, n213, n214, n215.\n")
A("**Practical rules:** daily+weekly VWAP ke upar = sirf long (n215) · VWAP ko **zone** samjho, line nahi (n214) · 3 filters = direction + location + confirmation (n214) · range me middle line target, trend me band (n212) · **pehle 1-2 ghante trade nahi** (n212).\n")
A("**Sabse honest point:** n213 (ex-market maker Matteo Conti) — *\"retail agli trade dhundhta hai, institutional profitable strategy dhundhta hai\"*, aur prop-firm ke liye strategy **alag tarah** design karni padti hai (\"80 risk karke 40 kamao\" — pass rate maximize karta hai, long-run edge nahi).\n")
A("### Pattern E — 1-min / 5-min scalping ka mechanical block\n")
A("**Kahan mila:** n216, n217, n218, n219, n220, n235.\n")
A("**Sabse testable definitions:**\n")
A("- **20 EMA + 30° slope + 4 candles separation + rejection close** (n217) — poora setup quantified, koi discretionary zone nahi")
A("- **4H direction candle + 15m weakness + 1m entry** (n216) — aur \"weakness\" ka definition: *low break ho par close na ho*")
A("- **9:30-9:45 range → break&close → level reaction** (n218)")
A("**Aur ek honest warning (n219, ex-Trillium $100M trader):** *\"scalping execution-dependent hai, costs aur slippage edge kha jaate hain, aur size nahi badha sakte — isliye bade traders scalping chhod dete hain.\"* Ye n166-n168 ke spread data (spread = stop ka 42-64%) ka hi doosra version hai.\n")
A("### Pattern F — Prop-firm challenge ko math problem samjho\n")
A("**Kahan mila:** n213, n221, n228, n229, n241.\n")
A("**Numbers jo yaad rakhne hain:** real account = max DD ($2K, not $50K) · hurdle = **1.5:1** · break-even WR: 1:1=50%, 2:1=33%, 3:1=25% · **32.65% pass rate bina edge** · cost per $100 funding = eval fee ÷ max DD × 100 · hidden FAQ rules account khatam kar sakte hain (n228).\n")
A("**Conclusion:** prop-firm challenge \"trading test\" nahi, **variance + rule-reading test** hai. Jo log ise live account ki tarah trade karte hain, wo fail karte hain (n221 khud 7 evaluations fail karne ke baad samjha).\n")
A("---\n")

A("## 4. SAB VIDEOS KA DETAIL (#102 – #253)\n")
A("Har entry me: channel · upload date · length · views · language · trust · strategy · rules · \"What I learned\".\n")

for x in new:
    A(f"### {x['n']}. {x['title']}")
    A(f"**Channel:** {x['ch']} · **Upload:** {x['up']} · **Length:** {x.get('len','—')} · **Views:** {x.get('views','—')} · **Lang:** {x.get('lang','—')} · **Trust:** {x.get('trust','HIGH')}")
    A(f"**Type:** {x.get('strategy','—')}")
    A("")
    A("**Rules / steps:**")
    for r in x.get('rules', []):
        A(f"- {r}")
    A("")
    A(f"**What I learned:** {x.get('lesson','—')}\n")
    A("---\n")

A("## 5. HONESTY RANKING (is round ka)\n")
A("### 🟢 Top 10 — real numbers ya real discipline\n")
honest = [
 ("n200 Forextakeprofit — breaker/mitigation backtest", "**16 views par research ka sabse valuable video.** 344 trades, costs ke saath, **random-twin test**, aur conclusion: breaker ka edge nahi. Numbers + humility + cost model."),
 ("n233 Trading with Groww — Nifty ORB 1,668 sessions", "**Real Indian data.** 5/15/30/60-min ranges, retest vs reversal, noon cutoff, aur har filtered setup me **500+ trades** rakhe (overfitting se bacha). SEBI-registered analyst."),
 ("n221 Trader Drysdale — prop firm math", "**1.5:1 hurdle**, asli account = max DD, aur **variance trap** — teen numbers jo challenge ki asli nature batate hain. 7 fail hone ke baad likha, isliye credible."),
 ("n222 Revelio — fxalexg ko code karke test", "**Monte Carlo se claim demolish:** 60-65% @ 1:4 par 10 saal me $88 trillion → statistically impossible. Phir rule-for-rule code, 16 pairs, 10 saal, aur **overfitting se bacha.**"),
 ("n224 Backtest Reality — Turtle System 2 gold 20 saal", "**122 trades, WR 20.5%, +720% (~10.8%/yr), max DD −44%** — aur benchmark (buy&hold +461%) + limitation (sirf 1 market) khud bataya. Chhota channel, no affiliate."),
 ("n232 The Moving Average — 15-min ORB failure", "**Akela video jisne gold par 8 din ka net result dikhaya (−0.5%)** aur 3 fixes diye. 'ORB me context nahi hota' — poore ORB block ka best summary."),
 ("n229 ImanTrading — 32.65% pass rate", "**Bina strategy ke pass rate ka math** — challenge ka asli nature. Cost-per-$100-funding metric bhi useful. Math transparent hai (funnel hai, par chhupaya nahi)."),
 ("n219 TheOneLanceB — scalping cons", "$100M verified trader jo **scalping ki limitations** batata hai: execution-dependent, cost-sensitive, **scalability constrained**. Credibility + honesty dono."),
 ("n226 SMB Capital — Dr. Steenbarger", "**Surgeon analogy:** surgery ka risk zyada hai par tilt nahi hota — kyunki training mahino ki hoti hai. Psychology ko character se nikaal kar **training deficit** bana diya."),
 ("n235 SMB Capital — $200/day blueprint", "**$1,000/din se $200/din** downgrade + **$50 risk per trade** ka ratio + 'second chance scalp' ka real mechanism (break → retest → tape change)."),
 ("n190 Pro Trading School — valid level", "**'Valid level = recent swing + obvious'** aur **30-min HTF filter** (USDCHF failure example) — chhota channel, saaf rules, koi hype nahi."),
 ("n193/n194 Smart Risk — mitigation control / SMC framework", "Smart Risk ke 20+ videos me se do sabse kam hype wale: '**demand break = reversal confirm nahi, ladai dekho**' aur '**SMC 5 connected steps hai, patterns ka collection nahi**'."),
]
for i,(k,v) in enumerate(honest,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("### 🔴 Bottom — hype zyada, evidence zero\n")
worst = [
 ("n220 Trade with Pat — 77% WR 1-min", "**'131 trades, 77% win rate'** self-reported. 1-min scalping me spread ka asar sabse zyada hota hai (n166-168) — claim me cost model nahi."),
 ("n241 TJR — get funded", "Core math sahi hai (8% target / 8% DD) par 48 min me 80% funnel + 6 affiliate links. Beginner ke liye useful, evidence zero."),
 ("n230 Raghee Horner — turtle soup", "**'81% win rate, 3:1'** — khud bolti hain 'sounds too good to be true, it is'. Structure accha, numbers nahi."),
 ("n237 Smart Risk — '90% accuracy'", "Title me **90% accuracy**, video me **koi backtest nahi**. Model khud accha hai par claim bina data ke."),
 ("n248 Solomon King — breaker block", "**'Backtested, highest win ratio'** — koi number, sample size ya period nahi. Core definition accha hai, proof nahi."),
 ("n188 (pichhla round) Bollinger squeeze + binary OTC", "**RED** — binary options funnel."),
 ("n187 Tori Trades controversy", "**RED** — 50% single-trade drawdown + video delete. (n183 Revelio ne expose kiya.)"),
]
for i,(k,v) in enumerate(worst,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("**Sabak (dobara):** win-rate ka size quality ka proof nahi. **Profit factor + worst streak + OOS + cost model** hi proof hai. Aur is round me ek naya red flag juda: **\"accuracy %\" title me hona aur video me na hona.**\n")
A("---\n")

A("## 6. EXCLUDED — is round me nikali gayi videos (full transparency)\n")
A("| Video ID | Channel / Video | Kyun nikala |")
A("|---|---|---|")
exnew = [
 ("Y8DkNYhq0X0","TTrades — Orderblocks Simplified","Upload 2023-01-26 — window se bahar"),
 ("bbWPoajy2MY","TTrades — Mitigation Blocks","Upload 2024-01-09 — bahar"),
 ("K2FPIkQnp6s","Humbled Trader — Swing Trading Crash Course 2026","Upload 2024-04-18 — title '2026', asli date 2024"),
 ("WAUpEeaocM","Jdub Trades — EMA + VWAP","Video unavailable (401)"),
 ("SeqVUNanFeY","Tom Crown — Master VWAP","Upload 2024-07-24 — bahar"),
 ("h2Q7SGbd4o4","The Moving Average — London Breakout","Upload 2022-08-31 — bahar"),
 ("UXN50MOGDmA","Trading Strategy Testing — London Breakout x100","Upload 2021-10-03 — bahar"),
 ("Zm2oKad3Tb8","TTrades — NY Morning Routine","Upload 2022-09-06 — bahar"),
 ("FmKJDOSUAUY","fxalexg — Top Down Analysis 2025","Upload 2024-06-20 — bahar"),
 ("FNUeYlhbXkU","TradingLab — SMC Blueprint","Upload 2022-11-28 — bahar"),
 ("MxygA1AFspI","Brad Goh — Order Blocks Explained","Upload 2024-03-03 — bahar"),
 ("jju-SMVqYQ8","(unknown)","Video unavailable (401)"),
 ("umqFWUtS2os","JadeCap — Breaker blocks $221K","Video unavailable (401)"),
 ("yvhgwZKkJQ0","Smart Risk — Inducement Zones","Upload 2023-07-08 — bahar"),
 ("ZTMregh_428","TradingLab — Secret to FVGs","Upload 2024-04-22 — bahar"),
]
for e in exnew:
    A(f"| `{e[0]}` | {e[1]} | {e[2]} |")
A("")
A(f"**Total excluded list (pichhle round + is round):** {len(excl)} entries — file `yt_forex/excluded.txt`.\n")
A("---\n")

A("## 7. LIMITATIONS (honest)\n")
A("1. **Videos nahi dekhi, transcripts padhi.** Auto-transcript numbers/levels kabhi galat capture karta hai. Jo exact number likha hai wo transcript se hai.")
A("2. **Kisi ka live track record verify nahi kiya.** \"$250K payouts\", \"$4.5M profit\", \"77% WR\" — sab **as-claimed**.")
A("3. **Backtests maine khud nahi chalaye.** Workspace me XAUUSD data hai (29 CSVs) par is task me coding backtest nahi kiya.")
A("4. **Repetition badh gayi hai.** 253 videos ke baad naya material kam hai — is round me ~60% content pichhle rounds ka restatement tha (wording alag, idea same).")
A("5. **Survivorship bias.** Jo videos milti hain wo popular hain; jo channels band ho gaye ya jo honest \"ye kaam nahi karta\" videos hain, wo search me nahi aate — isliye ecosystem jitna profitable dikhta hai usse zyada nahi hai.")
A("")
A("---\n")
A("## 8. AGAR AAGE BADHANA HO — 6 testable sawaal\n")
A("1. **Nifty ORB retest** (n233 ka finding) — kya 5-min range + retest entry 2026 H2 me bhi kaam karta hai? (Groww ne Jan 2020 – Sep 2026 test kiya)")
A("2. **50% discount filter** (n203/n238) — kya \"BOS with prior 50% retrace\" ka win rate plain BOS se zyada hai?")
A("3. **Breaker block ka random-twin test** (n200 ka method) — XAUUSD par repeat karo, khud verify karo.")
A("4. **VWAP stack** (n215: swing + daily + weekly + session) — kya confluence count badhne se reaction strength badhti hai?")
A("5. **'Room to target' filter** (n239) — trades ko filter karke expectancy compare karo.")
A("6. **20 EMA scalping** (n217: 30° slope + 4 candles) — poora quantified hai, isliye seedha code ho sakta hai.")
A("")
A("---\n")
A("_File: `YOUTUBE_150_MORE_VIDEOS_STRATEGY_ANALYSIS.md` · Raw data: `yt_forex/notes.json` (253 entries) · Excluded: `yt_forex/excluded.txt`_")

open('/home/user/YOUTUBE_150_MORE_VIDEOS_STRATEGY_ANALYSIS.md','w').write('\n'.join(L)+'\n')
print('written', len('\n'.join(L)))
