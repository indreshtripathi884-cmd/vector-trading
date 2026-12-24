import json, collections

d = json.load(open('/home/user/yt_forex/notes.json'))
d.sort(key=lambda x: x['n'])
excl = [l.rstrip('\n') for l in open('/home/user/yt_forex/excluded.txt') if l.strip()]

tagfreq = collections.Counter()
for x in d:
    for t in x.get('tags', []):
        tagfreq[t] += 1
trust = collections.Counter(x.get('trust', 'HIGH') for x in d)
years = collections.Counter(x['up'][:4] for x in d)
chans = collections.Counter(x['ch'] for x in d)

LABEL = {
 'structure': 'Market structure (BOS/CHoCH, HH-HL)',
 'session': 'Session / time-based trading (killzone, ORB, Asia range)',
 'liquidity': 'Liquidity (sweep, stop-hunt, draw on liquidity)',
 'risk_psych': 'Risk management / psychology / journaling',
 'ict': 'ICT concepts (FVG, IFVG, breaker, turtle soup, premium-discount)',
 'supply_demand': 'Supply & Demand zones',
 'course': 'Long-form course / curriculum',
 'classic': 'Classic TA (candle, S/R, fib, EMA, RSI, MACD, BB)',
 'gold': 'Gold (XAUUSD) specific',
 'setup': 'Tool / platform / playbook setup',
 'orb': 'Opening Range Breakout family',
 'ob_fvg': 'Order Block / FVG as entry model',
 'backtest': 'Actual backtest / numbers shown',
 'orderflow': 'Order flow (footprint, delta, absorption)',
 'macro': 'Macro fundamentals',
 'ai': 'AI / assistant use',
 'psychology': 'Psychology focus',
 'scalp': 'Scalping-specific',
}
NOTE = {
 'structure': 'Poore ecosystem ki backbone. Problem: BOS ki definition har channel me thodi alag hai — isliye "structure" ka matlab bhi badal jata hai.',
 'session': 'Sabse testable category. Isi me actual edge mil sakta hai (opening range + filter), kyunki time objective hai.',
 'liquidity': 'Sabse popular narrative, par sabse kam verifiable. "Liquidity hunt" ka proof retail ke paas kabhi nahi hota.',
 'risk_psych': 'Numbers yahan kam, motivation zyada. Jo 3-4 videos me actual risk math hai, wo baaki sabse zyada value rakhte hain.',
 'ict': 'Vocabulary ka jhagda: same cheez ke 5 naam (FVG = imbalance = inefficiency). Seekhne me isi se confusion hoti hai.',
 'supply_demand': 'SMC ka plain-English version — beginners ke liye sabse accessible. Par zone marking subjective rehti hai.',
 'course': 'Knowledge structured hai, par koi single edge nahi. Inhe "syllabus" samjho, "system" nahi.',
 'classic': 'Purana TA khatam nahi hua — 2026 me bhi fib/EMA/candle videos sabse zyada views la rahe hain.',
 'gold': '2026 ka content magnet. Gold ki "thin liquidity + impulsive" nature ko videos khud accept karti hain.',
 'setup': 'Tools sikhate hain, edge nahi. Journaling/backtesting wali videos actually zyada useful hain.',
 'orb': 'Do videos me real numbers mile (CandleX 63%, uGenesys 71%) — par ek 7-year study kehti hai raw ORB sirf 52%.',
 'ob_fvg': 'Entry refinement ka standard jawab. Par "kaunsa FVG" ka jawab har video alag deta hai (first/second/HTF/LTF).',
 'backtest': 'Sirf 4/101 videos me actual test hai. Yahi is poore ecosystem ka sabse bada gap hai.',
 'orderflow': 'Real order flow retail ke liye mushkil (spot forex me central book nahi). Isliye videos kam, aur jo hain wo futures par.',
 'macro': 'Gold ke liye sabse important layer (rates + dollar + risk) — par YouTube technical content isko ignore karta hai.',
 'ai': 'AI abhi "chart assistant" hai, predictor nahi. Sirf ek video me Claude + TradingView MCP dikha.',
 'psychology': 'Repeat content, par har naye trader ko dobara sunna padta hai.',
 'scalp': 'Scalping ka asli problem capital aur spread hai — ek video ne ye imandari se bola (n99).',
}

L = []
A = L.append

A("# 100+ FOREX YOUTUBE VIDEOS (2025 → DEC 2026)")
A("## Har Video Ka Skill / Strategy + Common Patterns Ka Honest Analysis\n")
A(f"_Banaya: 13 December 2026 · Videos padhi gayi: **{len(d)}** · Channels: **{len(chans)}** · Window: **2025-01-01 → 2026-12-13**_\n")
A("> Ye ek hi file me poora kaam rakhti hai: har video ka strategy + rules + mera honest verdict, phir common strategies ka frequency table, phir honesty ranking, aur aakhir me **exclude ki gayi videos ki list**. Kuch bhi chhoda nahi gaya.\n")
A("---\n")

A("## 1. METHODOLOGY — ye data kaise bana\n")
A("**Transcript raasta:** har video ka YouTube watch page fetch kiya aur sirf pehla chunk liya — usme metadata (title, channel, **exact upload date**, length, views, likes) + description + auto-transcript aata hai. Comments feed jaan-boojh kar ignore kiya (wo research data nahi hai).\n")
A("**Date verification (strict):** har video ki upload date 2025-01-01 → 2026-12-13 ke andar verify ki. **Title me \"2026\" likha hona date ka proof NAHI hai** — is trap me 6 videos phansi:\n")
A("| Video | Title kehta hai | Asli upload | Faisla |")
A("|---|---|---|---|")
A("| `ffqs_TdNOyo` WFRX | \"London session 2026\" | 2023-06-18 | ❌ Bahar |")
A("| `8nIoOnGOZU8` Tom Crown | \"Trendline... 2026\" | 2024-04-25 | ❌ Bahar |")
A("| `5MFXsjZGkDQ` Tom Crown | \"How To Trade Fibonacci In 2026\" | 2023-11-30 | ❌ Bahar |")
A("| `ig6Z2Gbk_LE` fxalexg | \"...In 2026\" | 2025-11-09 | ✅ Andar |")
A("| `FJGpHDA5Lrg` Inter Equity | \"...In 2026\" | 2025-11-05 | ✅ Andar |")
A("| `LldTbDYg9JI` Bankswithsam | \"Best Gold Strategy 2026\" | 2025-12-28 | ✅ Andar |")
A("")
A(f"**Result:** {years.get('2025',0)} videos 2025 ki + {years.get('2026',0)} videos 2026 ki = **{len(d)} valid**. Window ke bahar zero.\n")
A("**Language mix:** English, Hindi, Hinglish, Urdu, Bengali, Marathi, Filipino, Arabic. Kuch jagah auto-transcript kharab tha — maine har aisi jagah saaf likh diya (`trust: LOW` + reason).\n")
A("**Trust rating:**\n")
A("- **HIGH** — rules clear + real numbers/backtest, ya method itna objective ki test ho sake.")
A("- **MEDIUM** — method clear par verification nahi, ya transcript adhoora.")
A("- **LOW** — content kamzor / koi naya verify-able point nahi.")
A("- **RED** — marketing/scam signals.\n")
A(f"**Rating summary:** HIGH **{trust.get('HIGH',0)}** · MEDIUM **{trust.get('MEDIUM',0)}** · LOW **{trust.get('LOW',0)}** · RED **{trust.get('RED',0)}**\n")
A("---\n")

A("## 2. COMMON STRATEGIES — frequency table\n")
A("Har video ke tags count kiye. Neeche wo strategies hain jo **multiple videos me repeat** hoti hain — yahi YouTube forex education ka asli \"consensus\" hai:\n")
A("| # | Strategy / Concept | Videos | % | Comment |")
A("|---|---|---|---|---|")
order = ['structure','session','liquidity','risk_psych','ict','supply_demand','course','classic','gold','setup','orb','ob_fvg','backtest','orderflow','macro','ai','psychology','scalp']
for i, t in enumerate(order, 1):
    c = tagfreq.get(t, 0)
    if not c:
        continue
    A(f"| {i} | {LABEL[t]} | **{c}/{len(d)}** | {c*100/len(d):.0f}% | {NOTE[t]} |")
A("")
A("### 2.1 Ye table kya batata hai (5 conclusions)\n")
A("**1) Structure sabka common denominator hai (55%).** Har channel BOS/CHoCH se shuru karta hai. Par definition badalti rehti hai — kisi ke liye \"body close\", kisi ke liye \"wick\", kisi ke liye \"toddler test\" (n86). Isi wajah se do traders same chart par alag trade lete hain.\n")
A("**2) Time/session hi sabse testable edge hai (44%).** Asia range, London killzone, ORB, 8:20 gold open — ye sab objective hain. Aur jo 3 videos me actual numbers mile, wo sab **time-based** strategies thi (n21, n64, n91). Ye coincidence nahi.\n")
A("**3) Liquidity narrative 33% me hai par verification ~0%.** \"Stop hunt\" ka idea sabse popular hai. n97 (Christopher Creamer) ne isko seedha challenge kiya: *\"aggressors sirf counterparty dhoondhte hain, aapka 3-contract stop nahi\"*. Dono sach ho sakte hain — par YouTube par sirf ek side ka content hai.\n")
A("**4) Backtest sirf 4% videos me hai.** 101 me se 4. Aur unme se bhi 2 (n23, n26) aise hain jinke numbers bharose ke nahi. Yani **honest evidence ~2-3% videos me hai**. Ye is ecosystem ka sabse bada structural gap hai.\n")
A("**5) Order flow 2% — kyunki spot forex me central order book nahi hai.** Jo log order flow sikhate hain, wo futures (ES, NQ) par sikhate hain (n91, n97). Forex traders ke liye ye seedha copy nahi hota.\n")
A("---\n")

A("## 3. COMMON SETUPS — jo 5 patterns bar-bar repeat hue\n")
A("### Pattern A — Liquidity sweep → MSS → FVG/OB entry (sabse zyada repeat)\n")
A("**Kahan mila:** n1, n4, n6, n7, n14, n16, n18, n19, n20, n42, n45, n83, n88, n89, n92 aur bahut si.\n")
A("**Skeleton:** (1) HTF bias (daily/weekly close se) → (2) liquidity draw identify (PDH/PDL, equal highs, Asia high/low, trendline) → (3) sweep: wick bahar, **body andar close** → (4) MSS/CHoCH confirmation → (5) FVG ya OB par entry → (6) target = opposite liquidity.\n")
A("**Honest note:** Ye pattern 30+ videos me same hai — matlab ye **industry-standard** hai, na ki kisi ka secret. Isliye \"edge\" iske andar nahi, uske **filters** me hai (kaunsa FVG, kitna mitigation, kaunsa session).\n")
A("### Pattern B — Opening Range / Box breakout\n")
A("**Kahan mila:** n21 (Asia 00-07 UTC box + 20EMA daily filter), n22 (9:30 NY 5-min ORB), n23 (3×5-min candles), n24 (displacement ORB), n42 (9:30-9:45 + FVG confirm), n64 (killzone boxes 2-4 & 8-10 ET), n90 (gold 8:20/8:30 ORB + 20-day size filter), n91 (30-min OR + order flow), n96 (gold M5 EA).\n")
A("**Sabse important contradiction:** n91 ka 7-year study (2,696 breaks) kehta hai **raw ORB = 51.9% = coin flip**. Par n21 (63%, PF 2.4) aur n64 (71%, PF 2.3) profitable hain. Farq kya hai?\n")
A("- n21 me **daily 20 EMA directional filter** + fixed 8R partial management tha")
A("- n64 me **high-WR/low-RR** profile tha (avg win 20 pips vs avg loss 21) — yani WR 71% par PF sirf 2.3")
A("- n91 me filter = **live order flow read** (with-break 56.8% vs against 48.3%)\n")
A("**Conclusion:** ORB akela edge nahi hai. Edge **filter** me hai. Agar koi \"ORB strategy\" dikhaye bina filter ke, wo statistically coin flip bech raha hai.\n")
A("### Pattern C — Top-down multi-timeframe chain\n")
A("**Kahan mila:** n33, n43(jesse), n49, n67, n75, n79, n80, n81, n82, n83, n86, n98, n101.\n")
A("**Standard chain:** Weekly/Daily (bias) → 4H (structure/CRT) → 15m/5m/1m (execution).\n")
A("**Naye twists jo milay:**\n")
A("- **n33:** \"LTF sirf execution hai, direction nahi\" + **bodies se structure mark karo, wicks se nahi**")
A("- **n31:** valid pullback = fib ka **50% se zyada** retrace (concrete filter)")
A("- **n75:** daily bias = structure + **dealing range** + **weekly OHLC framework** (teen cheezein, sirf ek nahi)")
A("- **n81:** \"**weekly ka CURRENT BOS**\" anchor — purane BOS nahi")
A("- **n80:** \"har candle = 1 week\" → weekly chart noise-free hai, isliye bias weekly se\n")
A("### Pattern D — Zone quality filters (ye 2026 ka naya layer hai)\n")
A("Purane \"zone par entry lo\" ke baad ab **filters** aa gaye hain:\n")
A("- **n41 (Smart Risk): 30% mitigation rule** — zone ka kam se kam 30% bharne ka wait karo, warna aap doosron ki liquidity ban jaate ho")
A("- **n25 (Smart Risk): 3-factor zone quality** — inefficiency + BOS + pushed distance")
A("- **n68 (Bankswithsam): PEHLA FVG nahi, DOOSRA FVG** — pehla skip karo")
A("- **n89 (ICT live): bodies ko FVG ke lower half se bahar rakho**")
A("- **n58 (Bullish Bull Master): pre-breakout retest dhoka deta hai, post-breakout retest reliable**")
A("- **n57 (Tradevo): TWO-CANDLE rule** — doosri candle pehli candle ki **wick ke upar** close kare\n")
A("Ye sab ek hi direction me ja rahe hain: **\"pehli touch par entry\" ko band karo**. Ye 2026 ka sabse practical shift hai.\n")
A("### Pattern E — Risk ko drawdown se size karna\n")
A("**n87 (PJ Trades) ka framework:** risk = account ka % nahi, **max drawdown ka 20-25%**. $3,000 DD par $600-750 risk → $1,000 daily limit kabhi nahi tootegi + consistency rule bhi safe. Ye poore research me risk ka sabse structural answer hai.\n")
A("**n43 (Jesse Rogers) ka warning:** trailing drawdown **unrealized profit se bhi upar chalta hai aur wapas neeche nahi aata** — yani winning trade hold karna hi aapko blow kar sakta hai. Ye math koi nahi sikhata.\n")
A("---\n")

A("## 4. SAB VIDEOS KA DETAIL — ek-ek karke\n")
A("Har entry me: channel · upload date · length · views · language · strategy · rules · **\"What I learned\"** · trust. (Sequence video number ke hisaab se hai.)\n")

for x in d:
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

A("## 5. HONESTY RANKING — kaun sa video sach bol raha hai\n")
A("### 🟢 Top 8 — inme real numbers ya real discipline hai\n")
honest = [
 ("n21 CandleX — Asia Range Breakout gold", "57 trades, 63% → 1R, **PF 2.4**, +0.51R avg, **worst 5 losses**, aur **OOS 19 trades 53%, PF 1.9** bhi diya. Ye list ka sabse imandaar video hai."),
 ("n91 Sigmantra — ORB 7-year study", "1,754 sessions, 2,696 breaks, **held-out years par test**, 95% CI, aur khud bataya ki trade simulate nahi kiye + costs nahi. Research ka standard."),
 ("n62 TJR — updated strategy", "**Broker-connected TradeZella** journal: month-by-month P&L, 64.29% WR, 1:1.33 RR, aur break-even trades ka treatment bhi explain kiya."),
 ("n87 PJ Trades — prop firm", "Risk ko max-drawdown ke % se size karna + 'main $50,000 credit card debt me gaya tha' — failure bhi bataya."),
 ("n64 uGenesys — killzone box", "200 trades, 71% WR, **aur avg win 20 vs avg loss 21 dikhaya** — yani high-WR/low-RR ka sach chhupaya nahi. Ek fakeout loss bhi dikhaya."),
 ("n29 uGenesys — MACD + volume", "Raw crossover 180 trades **−700 pips** → filtered **+1,100 pips**. Before/after dono dikhaye."),
 ("n68 Bankswithsam — second FVG", "**'Ye strategy 50% accuracy degi'** + '6-7 mahine test karo warna video chhodo' — poore ecosystem me sabse imandaar expectation."),
 ("n27 fxalexg — perfect trade checklist", "**3 hafte tak koi trade nahi** lena + 'chart frame hatao' — discipline ko strategy se upar rakha."),
]
for i,(k,v) in enumerate(honest,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("### 🔴 Bottom 6 — inme hype zyada, evidence zero\n")
worst = [
 ("n23 The Morning Sweep", "32 views, koi backtest nahi, phir bhi '3 five-min candles' ko system bataya."),
 ("n24 Trade with Pat", "**79.45% win rate / 1000 trades backtest** claim — koi statement, koi cost model nahi."),
 ("n26 Trade with Pat", "**'65-75% markets range karte hain' statistic ChatGPT se liya** — circular sourcing."),
 ("n37 NEXTPIP", "Channel description kehta hai **'largest pump network, 2000% gain signals'** + free bot Telegram se + paid 'sniper bot' link. **RED**."),
 ("n71 Banglorefxbro", "**'2.6 formula'** — number kahan se aaya, koi justification/backtest nahi. Magic number = red flag."),
 ("n72 Divyansh Arora", "9/26 EMA crossover, **'60% accuracy'** bina data — aur 60% + 1:3 RR ka matlab 2.8R expectancy hota hai, jo realistic nahi."),
]
for i,(k,v) in enumerate(worst,1):
    A(f"**{i}. {k}** — {v}")
A("")
A("**Sabak:** win-rate ka size quality ka proof nahi hai. **Profit factor + worst streak + OOS test** hi proof hai.\n")
A("---\n")

A("## 6. JO FILE ME HAI AUR JO NAHI HAI (honest limitations)\n")
A("**Kya is file me hai:** 101 videos, har video ke rules, common patterns ka frequency table, honesty ranking, aur excluded list.\n")
A("**Kya nahi hai — aur kyun:**\n")
A("1. **Main videos nahi dekh paya, transcripts padhe.** Whisper auto-transcript hai — numbers/levels kabhi galat capture hote hain. Jo bhi exact number likha hai, wo transcript se hai.\n")
A("2. **Kisi ka bhi live track record verify nahi kiya.** Myfxbook/broker statement links milte hain par unhe open nahi kiya — isliye \"$100K/month\" type claims sirf **as-claimed** likhe hain.\n")
A("3. **Backtests maine khud nahi chalaye.** Workspace me XAUUSD data hai (29 CSVs), par is task me coding backtest nahi kiya — ye alag kaam hai.\n")
A("4. **6 videos replace nahi ho payi:** 3 window se bahar thin (ffqs_TdNOyo, 8nIoOnGOZU8, 5MFXsjZGkDQ), aur 3 ka transcript nahi mila / kuch tha hi nahi (xFMp9xKdLg8, _X9QjeS8coQ, q4KOmWuSLeA). Unki jagah 8 replacement videos padhi gayi — isliye total **101** hai.\n")
A("**Kya karna chahiye (agar aage badhana ho):** in 4 sawaalon ka test:\n")
A("1. Kya ORB me **opening range size filter** (n90 ka 20-day average) PF badhata hai? — XAUUSD M5 par test ho sakta hai.")
A("2. Kya **30% mitigation rule** (n41) entry ki quality badhati hai? — zone touch ke baad ka MFE/MAE compare karo.")
A("3. Kya **monthly candle ka week-2 manipulation** pattern (n95) XAUUSD par 24 mahine me dikhta hai?")
A("4. Kya **'second FVG'** (n68) first FVG se better hai? — same period, dono counts.\n")
A("---\n")

A("## 7. EXCLUDED — jo videos nikal di gayi (poori transparency)\n")
A("| Video ID | Channel / Video | Kyun nikala |")
A("|---|---|---|")
for e in excl:
    p = e.split('|')
    vid = p[0]
    rest = ' · '.join(p[1:]) if len(p) > 1 else ''
    A(f"| `{vid}` | {rest} |")
A("")
A("**Note:** `kxh_3__oAqg` (RD Concepts) ko pehle nikala gaya tha aur `n` numbers renumber kar diye gaye — wo ab na notes me hai na is excluded list me dobara count hota hai.\n")
A("---\n")
A("_File: `YOUTUBE_100_VIDEOS_2025_2026_STRATEGY_ANALYSIS.md` · Raw structured data: `yt_forex/notes.json` · Exclude list: `yt_forex/excluded.txt`_")

open('/home/user/YOUTUBE_100_VIDEOS_2025_2026_STRATEGY_ANALYSIS.md','w').write('\n'.join(L)+'\n')
print("written", len('\n'.join(L)))
