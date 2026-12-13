// Scheduled poll: private database cron token -> protected Edge -> Twelve Data -> RLS-protected candles.
const json=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
Deno.serve(async(req)=>{
 if(req.method!=='POST')return json({error:'Method not allowed'},405);
 const host=Deno.env.get('SUPABASE_URL'),service=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY'),key=Deno.env.get('TWELVEDATA_API_KEY');
 if(!host||!service||!key)return json({status:'NOT CONFIGURED'},503);
 const auth=req.headers.get('x-job-token')||'';
 if(!/^[a-f0-9]{64}$/.test(auth))return json({error:'Unauthorized'},403);
 const rpc=await fetch(new URL('/rest/v1/rpc/fx_job_authorized',host),{method:'POST',headers:{apikey:service,Authorization:`Bearer ${service}`,'Content-Type':'application/json'},body:JSON.stringify({p_token:auth})});
 if(!rpc.ok||await rpc.json()!==true)return json({error:'Unauthorized'},403);
 // Free tier budget: poll only weekdays 04:00–12:00 UTC (09:30–17:30 IST), at most 480 requests/day.
 const now=new Date(),day=now.getUTCDay(),hour=now.getUTCHours();
 if(day===0||day===6||hour<4||hour>=12)return json({status:'OUTSIDE_MONITORING_WINDOW'});
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),12000);
 try{
  const url=new URL('https://api.twelvedata.com/time_series');
  const pollSymbol='EUR/USD'; // TODO: expand to all 12 after TwelveData quota check
  for(const [k,v] of Object.entries({symbol:pollSymbol,interval:'1min',outputsize:'5',timezone:'UTC',apikey:key}))url.searchParams.set(k,v);
  const res=await fetch(url,{signal:ctrl.signal,redirect:'error'});
  if(!res.ok)return json({status:'PROVIDER UNAVAILABLE',http_status:res.status},502);
  const data=await res.json();
  if(data.status==='error'||!Array.isArray(data.values))return json({status:'PROVIDER ERROR',code:data.code??null},502);
  const cutoff=Math.floor(Date.now()/60000)*60000;
  const candles=[];
  for(const v of data.values){
    const o=Number(v.open),h=Number(v.high),l=Number(v.low),c=Number(v.close);
    const t=Date.parse(String(v.datetime).replace(' ','T')+'Z');
    if(!Number.isFinite(t)||![o,h,l,c].every(x=>Number.isFinite(x)&&x>0)||h<Math.max(o,c,l)||l>Math.min(o,c,h))return json({status:'INVALID DATA'},502);
    if(t+60000<=cutoff&&t>=cutoff-600000)candles.push({symbol:'EUR/USD',candle_time:new Date(t).toISOString(),open:o,high:h,low:l,close:c,source:'Twelve Data',volume:v.volume?Number(v.volume):null});
  }
  if(!candles.length)return json({status:'NO RECENT CLOSED CANDLES'},502);
  const db=await fetch(new URL('/rest/v1/fx_candles',host),{method:'POST',headers:{apikey:service,Authorization:`Bearer ${service}`,'Content-Type':'application/json',Prefer:'resolution=ignore-duplicates,return=minimal'},body:JSON.stringify(candles),signal:ctrl.signal});
  if(!db.ok)return json({status:'DATABASE ERROR',http_status:db.status},502);
  return json({status:'STORED',attempted:candles.length,newest:candles[0].candle_time});
 }catch{return json({status:'CONNECTION ERROR'},502)}finally{clearTimeout(timer)}
});
