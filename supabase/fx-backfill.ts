// Protected one-month EUR/USD backfill; one 48-hour UTC window per invocation. No synthetic candles.
const out=(x:unknown,s=200)=>new Response(JSON.stringify(x),{status:s,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
Deno.serve(async(req)=>{
 if(req.method!=='POST')return out({error:'POST only'},405);
 const h=Deno.env.get('SUPABASE_URL'),svc=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY'),key=Deno.env.get('TWELVEDATA_API_KEY');
 if(!h||!svc||!key)return out({status:'NOT CONFIGURED'},503);
 const token=req.headers.get('x-job-token')||'';
 if(!/^[0-9a-f]{64}$/.test(token))return out({error:'Unauthorized'},403);
 const headers={apikey:svc,Authorization:`Bearer ${svc}`,'Content-Type':'application/json'};
 const auth=await fetch(new URL('/rest/v1/rpc/fx_job_authorized',h),{method:'POST',headers,body:JSON.stringify({p_token:token})});
 if(!auth.ok||await auth.json()!==true)return out({error:'Unauthorized'},403);
 const stateUrl=new URL('/rest/v1/fx_backfill_state',h);
 stateUrl.searchParams.set('symbol','eq.EUR/USD');stateUrl.searchParams.set('select','symbol,next_end,completed');
 const stateRes=await fetch(stateUrl,{headers});
 if(!stateRes.ok)return out({status:'STATE UNAVAILABLE'},502);
 const state=(await stateRes.json())[0];if(!state)return out({status:'STATE MISSING'},503);
 if(state.completed)return out({status:'COMPLETE'});
 const end=new Date(state.next_end),start=new Date(end.getTime()-48*3600000),limit=new Date(Date.now()-30*86400000);
 async function patch(values:Record<string,unknown>){const u=new URL('/rest/v1/fx_backfill_state',h);u.searchParams.set('symbol','eq.EUR/USD');const r=await fetch(u,{method:'PATCH',headers:{...headers,Prefer:'return=minimal'},body:JSON.stringify({...values,updated_at:new Date().toISOString()})});if(!r.ok)throw Error('State update failed')}
 if(end<=limit){await patch({completed:true,last_error:null});return out({status:'COMPLETE',one_month_window:true})}
 const url=new URL('https://api.twelvedata.com/time_series');
 const fmt=(d:Date)=>d.toISOString().replace('T',' ').slice(0,19);
 for(const [k,v] of Object.entries({symbol:'EUR/USD',interval:'1min',start_date:fmt(start),end_date:fmt(end),outputsize:'5000',timezone:'UTC',apikey:key}))url.searchParams.set(k,v);
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),25000);
 try{
  const r=await fetch(url,{signal:ctl.signal,redirect:'error'});
  if(r.status===429)return out({status:'RATE LIMITED'},429);
  if(!r.ok)return out({status:'PROVIDER UNAVAILABLE',code:r.status},502);
  const payload=await r.json();
  if(payload.status==='error'){
   // Only skip clearly closed weekend windows; never skip an unknown provider error.
   const closed=[start,start.getTime()+86400000].every(v=>{const d=new Date(v).getUTCDay();return d===0||d===6});
   if(closed){await patch({next_end:start.toISOString(),last_error:null});return out({status:'MARKET CLOSED WINDOW'})}
   await patch({last_error:String(payload.message||'Provider returned error').slice(0,150)});
   return out({status:'PROVIDER ERROR',code:payload.code??null},502);
  }
  if(!Array.isArray(payload.values)||!payload.values.length)return out({status:'EMPTY WINDOW; CURSOR UNCHANGED'},502);
  if(payload.values.length>=5000)return out({status:'WINDOW TRUNCATED; CURSOR UNCHANGED'},502);
  const rows=[];
  for(const v of payload.values){const o=Number(v.open),hi=Number(v.high),lo=Number(v.low),c=Number(v.close),time=Date.parse(String(v.datetime).replace(' ','T')+'Z');
   if(!Number.isFinite(time)||![o,hi,lo,c].every(n=>Number.isFinite(n)&&n>0)||hi<Math.max(o,lo,c)||lo>Math.min(o,c,hi))return out({status:'INVALID OHLC; CURSOR UNCHANGED'},502);
   if(time>=start.getTime()&&time<=end.getTime())rows.push({symbol:'EUR/USD',candle_time:new Date(time).toISOString(),open:o,high:hi,low:lo,close:c,source:'Twelve Data',volume:v.volume?Number(v.volume):null});
  }
  if(!rows.length)return out({status:'EMPTY VALID WINDOW'},502);
  for(let i=0;i<rows.length;i+=500){const write=await fetch(new URL('/rest/v1/fx_candles',h),{method:'POST',headers:{...headers,Prefer:'resolution=ignore-duplicates,return=minimal'},body:JSON.stringify(rows.slice(i,i+500)),signal:ctl.signal});if(!write.ok)return out({status:'DATABASE ERROR',code:write.status,window_unchanged:true},502)}
  await patch({next_end:start.toISOString(),last_error:null});
  return out({status:'STORED',symbol:'EUR/USD',attempted:rows.length,window_start:start.toISOString(),window_end:end.toISOString()});
 }catch{return out({status:'CONNECTION ERROR; CURSOR UNCHANGED'},502)}finally{clearTimeout(timer)}
});
