// Protected manual ingest; only service_role JWT can write. Does not generate predictions.
const reply=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
Deno.serve(async req=>{
 if(req.method!=='POST')return reply({error:'POST required'},405);
 const token=req.headers.get('Authorization')?.replace(/^Bearer /i,'')||'';
 let role='';try{role=JSON.parse(atob(token.split('.')[1].replace(/-/g,'+').replace(/_/g,'/'))).role}catch{}
 if(role!=='service_role')return reply({error:'Service role required; never put service key in mobile app'},403);
 const key=Deno.env.get('TWELVEDATA_API_KEY'),host=Deno.env.get('SUPABASE_URL'),service=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
 if(!key||!host||!service)return reply({error:'Server secrets missing'},503);
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),18000);
 try{
  const url=new URL('https://api.twelvedata.com/time_series');
  const supSymbol=new URL(req.url).searchParams.get('symbol')||'EUR/USD';
  for(const [k,v] of Object.entries({symbol:supSymbol,interval:'1min',outputsize:'1000',timezone:'UTC',apikey:key}))url.searchParams.set(k,v);
  const res=await fetch(url,{signal:ctrl.signal,redirect:'error'});
  if(!res.ok)return reply({status:'PROVIDER ERROR',http_status:res.status},502);
  const data=await res.json();
  if(data.status==='error')return reply({status:'PROVIDER ERROR',code:data.code??null,detail:String(data.message||'Data unavailable').slice(0,140)},502);
  if(!Array.isArray(data.values)||!data.values.length)return reply({status:'NO DATA',detail:'No historical candles for '+supSymbol},502);
  const candles=[];
  for(const item of data.values){
   const o=Number(item.open),h=Number(item.high),l=Number(item.low),c=Number(item.close);
   const t=new Date(String(item.datetime).replace(' ','T')+'Z');
   if(!Number.isFinite(t.getTime())||![o,h,l,c].every(v=>Number.isFinite(v)&&v>0)||h<Math.max(o,c,l)||l>Math.min(o,c,h))return reply({status:'INVALID DATA',detail:'Malformed OHLC or timestamp'},502);
   candles.push({symbol:supSymbol,candle_time:t.toISOString(),open:o,high:h,low:l,close:c,volume:item.volume?Number(item.volume):null,source:'Twelve Data'});
  }
  // Only fully closed one-minute candles, never incomplete current bar.
  const cutoff=Math.floor(Date.now()/60000)*60000;
  const closed=candles.filter(v=>new Date(v.candle_time).getTime()+60000<=cutoff);
  if(!closed.length)return reply({status:'NO CLOSED CANDLES'},502);
  const endpoint=new URL('/rest/v1/fx_candles',host);
  let saved=0;
  for(let i=0;i<closed.length;i+=200){
   const r=await fetch(endpoint,{method:'POST',headers:{apikey:service,Authorization:`Bearer ${service}`,'Content-Type':'application/json',Prefer:'resolution=ignore-duplicates,return=minimal'},body:JSON.stringify(closed.slice(i,i+200)),signal:ctrl.signal});
   if(!r.ok)return reply({status:'DATABASE ERROR',http_status:r.status,attempted:saved},502);
   saved+=Math.min(200,closed.length-i);
  }
  return reply({status:'STORED',symbol:supSymbol,attempted:closed.length,earliest:closed.at(-1)?.candle_time,latest:closed[0].candle_time,note:'Latest 1000 requested; six-month backfill, scheduling and model training not yet completed'});
 }catch{return reply({status:'CONNECTION ERROR',detail:'Market provider or database operation failed'},502)}finally{clearTimeout(timer)}
});
