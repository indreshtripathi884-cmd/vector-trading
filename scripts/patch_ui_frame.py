#!/usr/bin/env python3
"""Patch the single-file UI bundle.

1. Card quote price comes from the verified candles (same source as the change).
   Before: the stale 90-candle snapshot won, so the card showed the demo price.
2. GET requests retry twice before the app falls back to demo data. Before: one
   slow or failed call made the whole page show simulated prices.
3. 9:16 portrait frame on wide screens: the app runs in a 500x889 phone viewport,
   scaled to fit an opaque 9:16 box. Real phones are not changed.
4. Pair pill flags follow the pair. Before: every pair showed the GB and NZ
   flags, so EUR/USD looked like GBP/NZD.

Idempotent.
"""
import pathlib
import sys

INDEX = pathlib.Path("index.html")

PRICE_OLD = (
    'W=((Y=T==null?void 0:T.at(-1))==null?void 0:Y.close)??'
    '(h==null?void 0:h.livePrice)??'
    '((et=(I=F==null?void 0:F.at)==null?void 0:I.call(F,-1))==null?void 0:et.close)??u.price'
)
PRICE_NEW = (
    'W=((et=(I=F==null?void 0:F.at)==null?void 0:I.call(F,-1))==null?void 0:et.close)??'
    '(h==null?void 0:h.livePrice)??'
    '((Y=T==null?void 0:T.at(-1))==null?void 0:Y.close)??u.price'
)

RETRY_OLD = "const p=await fetch(o,{...f,headers:g});if(!p.ok){"
RETRY_NEW = (
    'let p=null;const _n=r?1:3;for(let _i=0;_i<_n;_i++){'
    'try{p=await fetch(o,{...f,headers:g});if(p.ok)break}catch(_e){p=null}'
    'if(_i+1<_n)await new Promise(_r=>setTimeout(_r,600+400*_i))}'
    'if(!p)throw new Error("network error");if(!p.ok){'
)
RETRY_MARK = "const _n=r?1:3;"

FLAG_OLD = 'c.jsx("span",{className:"clone-asset-flags","aria-hidden":!0,children:"🇬🇧🇳🇿"})'
FLAG_NEW = (
    'c.jsx("span",{className:"clone-asset-flags","aria-hidden":!0,children:'
    '{"EUR/USD":"🇪🇺🇺🇸","GBP/USD":"🇬🇧🇺🇸","USD/JPY":"🇺🇸🇯🇵",'
    '"AUD/USD":"🇦🇺🇺🇸","NZD/USD":"🇳🇿🇺🇸","USD/CAD":"🇺🇸🇨🇦"}[u.pair]||"🇪🇺🇺🇸"})'
)
FLAG_MARK = '"EUR/USD":"🇪🇺🇺🇸"'

FRAME_MARK = "vektor-916-frame"
FRAME_VER = "vektor-916-frame v3"
FRAME_BLOCK = """<!-- vektor-916-frame v3 -->
<div id="f9host" style="display:none"></div>
<script>(function(){try{
if(location.search.indexOf("frame=1")>=0)return;
if(window.innerWidth<700)return;
var host=document.getElementById("f9host");
if(!host)return;
var W=500,H=889;
host.setAttribute("style","position:fixed;inset:0;z-index:2147483000;background:#05070b;display:none;align-items:center;justify-content:center");
var box=document.createElement("div");
box.setAttribute("style","position:relative;overflow:hidden;border-radius:18px;background:#05070b;box-shadow:0 18px 60px rgba(0,0,0,.65)");
var fr=document.createElement("iframe");
fr.title="Vektor app (9:16)";
fr.src=location.pathname+location.search+(location.search?"&":"?")+"frame=1";
fr.style.cssText="border:0;background:#05070b;display:block;transform-origin:top left;width:"+W+"px;height:"+H+"px";
var done=false;
fr.onload=function(){done=true;try{var d=fr.contentDocument,s=d.createElement("style");s.textContent="html{scrollbar-width:none}html,body{overflow-x:hidden}::-webkit-scrollbar{width:0;height:0}";d.head.appendChild(s)}catch(e){}};
box.appendChild(fr);
host.appendChild(box);
function fit(){var k=Math.min(window.innerWidth*0.94/W,window.innerHeight*0.94/H);box.style.width=Math.round(W*k)+"px";box.style.height=Math.round(H*k)+"px";fr.style.transform="scale("+k+")";host.style.display="flex"}
fit();
window.addEventListener("resize",fit);
setTimeout(function(){if(!done){host.setAttribute("style","display:none");host.innerHTML=""}},9000);
}catch(e){var h=document.getElementById("f9host");if(h){h.setAttribute("style","display:none");h.innerHTML=""}}})();</script>
</body>"""


def current_block(text: str):
    """Return the existing frame block, or None."""
    if FRAME_MARK not in text:
        return None
    start = text.index(FRAME_MARK)
    end = text.rindex("</body>") + len("</body>")
    return text[start:end]


def main() -> int:
    text = INDEX.read_text(encoding="utf-8")
    changed = []

    if PRICE_OLD in text:
        text = text.replace(PRICE_OLD, PRICE_NEW, 1)
        changed.append("quote-price")
    elif PRICE_NEW not in text:
        print("FAIL: quote price pattern not found", file=sys.stderr)
        return 1

    if RETRY_MARK not in text:
        if RETRY_OLD not in text:
            print("FAIL: request helper not found", file=sys.stderr)
            return 1
        text = text.replace(RETRY_OLD, RETRY_NEW, 1)
        changed.append("retry")

    if FLAG_MARK not in text:
        if FLAG_OLD not in text:
            print("FAIL: pair flag pill not found", file=sys.stderr)
            return 1
        text = text.replace(FLAG_OLD, FLAG_NEW, 1)
        changed.append("pair-flags")

    if FRAME_VER not in text:
        block = current_block(text)
        if block is not None:
            i = text.index(FRAME_MARK)
            j = text.rindex("</body>") + len("</body>")
            text = text[:i] + text[j:]
        if "</body>" in text:
            text = text.replace("</body>", FRAME_BLOCK, 1)
        elif "</html>" in text:
            k = text.rindex("</html>")
            text = text[:k] + FRAME_BLOCK + "\n" + text[k:]
        else:
            print("FAIL: no </body> and no </html>", file=sys.stderr)
            return 1
        changed.append("frame-9x16")

    if not changed:
        print("no change needed")
        return 0

    INDEX.write_text(text, encoding="utf-8")
    print("patched: " + ",".join(changed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
