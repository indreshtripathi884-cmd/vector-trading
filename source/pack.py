from pathlib import Path
import base64
p=Path('site')
def data(n,m):return 'data:'+m+';base64,'+base64.b64encode((p/n).read_bytes()).decode()
s=(p/'index.html').read_text().replace('<link rel=stylesheet href=style.css>','<style>'+(p/'style.css').read_text().replace('i.woff2',data('i.woff2','font/woff2'))+'</style>')
for n in ['app.js','icons.js','market-data.js','supabase-auth.js']:
 a=(p/n).read_text().replace('${x.slice(0,2).toLowerCase()}.png','${images[x.slice(0,2).toLowerCase()]}');s=s.replace(f'<script src={n}></script>','<script>'+a+'</script>')
import json
s=s.replace('<body>','<body><script>const images='+json.dumps({f.stem:data(f.name,'image/png') for f in p.glob('*.png')})+'</script>');Path('Q-bot.html').write_text(s)
