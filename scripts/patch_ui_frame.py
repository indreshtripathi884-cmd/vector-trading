#!/usr/bin/env python3
"""Patch the single-file UI bundle.

1. Card quote price must come from the verified candles (same source as the
   change value). Before: the stale 90-candle snapshot won, so the card showed
   the demo price.
2. Add a 9:16 portrait frame for wide screens. On a wide screen the app is
   shown inside a 9:16 frame (a same-page iframe), so its own mobile layout is
   used. Real phones are not changed.

The script is idempotent: run it again and it does nothing.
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

FRAME_MARK = "vektor-916-frame"
FRAME_BLOCK = """<!-- vektor-916-frame -->
<div id="f9host" style="display:none"></div>
<script>(function(){try{
if(location.search.indexOf("frame=1")>=0)return;
if(window.innerWidth<700)return;
var host=document.getElementById("f9host");
if(!host)return;
host.setAttribute("style","position:fixed;inset:0;z-index:2147483000;display:flex;align-items:center;justify-content:center;background:#05070b;padding:0");
var sep=location.search?"&":"?";
var f=document.createElement("iframe");
f.title="Vektor app (9:16)";
f.src=location.pathname+location.search+sep+"frame=1";
f.style.cssText="border:0;background:#05070b;border-radius:16px;overflow:hidden;aspect-ratio:9/16;height:min(96vh,calc(96vw*16/9));width:auto;box-shadow:0 18px 60px rgba(0,0,0,.65)";
var done=false;
f.onload=function(){done=true;document.documentElement.style.overflow="hidden"};
host.appendChild(f);
setTimeout(function(){if(!done){host.setAttribute("style","display:none");host.innerHTML=""}},7000);
}catch(e){var h=document.getElementById("f9host");if(h){h.setAttribute("style","display:none");h.innerHTML=""}}})();</script>
</body>"""


def main() -> int:
    text = INDEX.read_text(encoding="utf-8")
    changed = []

    if PRICE_OLD in text:
        text = text.replace(PRICE_OLD, PRICE_NEW, 1)
        changed.append("quote-price")
    elif PRICE_NEW not in text:
        print("FAIL: quote price pattern not found", file=sys.stderr)
        return 1

    if FRAME_MARK not in text:
        if "</body>" not in text:
            print("FAIL: no </body>", file=sys.stderr)
            return 1
        text = text.replace("</body>", FRAME_BLOCK, 1)
        changed.append("frame-9x16")

    if not changed:
        print("no change needed")
        return 0

    INDEX.write_text(text, encoding="utf-8")
    print("patched: " + ",".join(changed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
