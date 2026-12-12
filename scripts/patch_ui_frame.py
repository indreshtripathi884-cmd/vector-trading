#!/usr/bin/env python3
"""Patch the single-file UI bundle.

1. Card quote price must come from the verified candles (same source as the
   change value). Before: the stale 90-candle snapshot won, so the card showed
   the demo price.
2. Add a 9:16 portrait frame for wide screens. The app is shown in a 500x889
   frame scaled to fit, so its own phone layout is used and fits. Real phones
   are not changed.

Idempotent: it rebuilds the frame block on every run and leaves the file alone
when nothing changes.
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
FRAME_VER = "vektor-916-frame v2"
FRAME_BLOCK = """<!-- vektor-916-frame v2 -->
<div id="f9host" style="display:none"></div>
<script>(function(){try{
if(location.search.indexOf("frame=1")>=0)return;
if(window.innerWidth<700)return;
var host=document.getElementById("f9host");
if(!host)return;
var W=500,H=889;
host.setAttribute("style","position:fixed;inset:0;margin:auto;z-index:2147483000;overflow:hidden;border-radius:18px;background:#05070b;box-shadow:0 18px 60px rgba(0,0,0,.65);display:none");
var fr=document.createElement("iframe");
fr.title="Vektor app (9:16)";
fr.src=location.pathname+location.search+(location.search?"&":"?")+"frame=1";
fr.style.cssText="border:0;background:#05070b;display:block;transform-origin:top left;width:"+W+"px;height:"+H+"px";
var done=false;
fr.onload=function(){done=true;try{var d=fr.contentDocument,s=d.createElement("style");s.textContent="html{scrollbar-width:none}html,body{overflow-x:hidden}::-webkit-scrollbar{width:0;height:0}";d.head.appendChild(s)}catch(e){}};
host.appendChild(fr);
function fit(){var k=Math.min(window.innerWidth*0.96/W,window.innerHeight*0.96/H);host.style.width=Math.round(W*k)+"px";host.style.height=Math.round(H*k)+"px";host.style.display="block";fr.style.transform="scale("+k+")"}
fit();
window.addEventListener("resize",fit);
setTimeout(function(){if(!done){host.setAttribute("style","display:none");host.innerHTML=""}},7000);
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
