// Authenticated, read-only client API. Service credentials never leave the Edge runtime.
const cors={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'authorization,apikey,content-type','Access-Control-Allow-Methods':'GET,OPTIONS','Cache-Control':'no-store'};
const response=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{...cors,'Content-Type':'application/json'}});
Deno.serve(async(req)=>{
 if(req.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
 if(req.method!=='GET')return response({error:'Read-only endpoint'},405);
 const host=Deno.env.get('SUPABASE_URL'),svc=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
 if(!host||!svc)return response({error:'Service unavailable'},503);
 const bearer=req.headers.get('Authorization')||'';
 if(!bearer.startsWith('Bearer '))return response({error:'Login required'},401);
 // Verify the actual user, not merely presence of an API key or a decoded JWT.
 const who=await fetch(new URL('/auth/v1/user',host),{headers:{apikey:svc,Authorization:bearer}});
 if(!who.ok)return response({error:'Session expired; log in again'},401);
 const user=await who.json();if(!user?.id||user?.role!=='authenticated')return response({error:'User login required'},403);
 const url=new URL(req.url),view=url.searchParams.get('view')||'status';
 const headers={apikey:svc,Authorization:`Bearer ${svc}`};
 async function read(path:string){const r=await fetch(new URL(path,host),{headers});if(!r.ok)throw Error('Database unavailable');return r.json()}
 try{
  if(view==='status'){
   const [rows,models,backfill]=await Promise.all([
    read('/rest/v1/rpc/fx_system_readiness'),
    read('/rest/v1/fx_model_versions?select=symbol,duration_minutes,version,trained_at,test_samples,test_accuracy,test_brier,status&order=trained_at.desc&limit=20'),
    read('/rest/v1/fx_backfill_state?select=symbol,next_end,completed,updated_at,last_error&limit=1')]);
   return response({readiness:rows,models,backfill:backfill[0]||null,provider:{market:'CONNECTED ON TEST; FRESHNESS FROM CANDLES',ai:'CATALOG VERIFIED; INFERENCE UNVERIFIED'},engine_active:false});
  }
  if(view==='market'){
   const symbol=url.searchParams.get('symbol')||'EUR/USD';
   const allowed=['EUR/USD','GBP/USD','USD/JPY','AUD/USD','USD/CAD','EUR/GBP','GBP/JPY','CHF/JPY','EUR/CAD','GBP/CHF','GBP/NZD','NZD/USD'];
   if(!allowed.includes(symbol))return response({symbol,available:false,reason:'No verified feed configured for this pair',candles:[]});
   const rows=await read(`/rest/v1/fx_candles?symbol=eq.${encodeURIComponent(symbol)}&select=candle_time,open,high,low,close,volume,source&order=candle_time.desc&limit=240`);
   return response({symbol,available:rows.length>0,candles:rows.reverse(),source:rows[0]?.source||null});
  }
  if(view==='history'){
   const rows=await read('/rest/v1/fx_predictions?select=id,symbol,direction,up_probability,down_probability,duration_minutes,chart_frame_minutes,entry_price,created_at,expires_at,model_version,source,explanation,fx_prediction_results(outcome,actual_price,evaluated_at)&order=created_at.desc&limit=100');
   return response({predictions:rows});
  }
  if(view==='analytics'){
   const [summary,backfill]=await Promise.all([read('/rest/v1/fx_live_accuracy?select=*'),read('/rest/v1/fx_backfill_state?select=symbol,next_end,completed,last_error&limit=1')]);
   return response({live:summary[0]||null,backfill:backfill[0]||null,backtest:null});
  }
  return response({error:'Unsupported view'},400);
 }catch{return response({error:'Data temporarily unavailable'},503)}
});
