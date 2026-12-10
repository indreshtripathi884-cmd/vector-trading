// Deployed as ai-check. APInex catalog check only; no market prices or prediction probabilities are generated.
Deno.serve(async(req)=>{
 const out=(v:unknown,s=200)=>new Response(JSON.stringify(v),{status:s,headers:{'Content-Type':'application/json','Cache-Control':'no-store'}});
 if(req.method!=='GET')return out({error:'GET required'},405);
 const key=Deno.env.get('APINEX_API_KEY');
 if(!key)return out({status:'NOT CONFIGURED',detail:'Add APINEX_API_KEY in Edge Functions Secrets'},503);
 const ctrl=new AbortController();const timer=setTimeout(()=>ctrl.abort(),8000);
 try{
  const res=await fetch('https://api.apinex.bond/v1/models',{headers:{Authorization:`Bearer ${key}`},signal:ctrl.signal,redirect:'error'});
  if(res.status===401||res.status===403)return out({status:'AUTHENTICATION FAILED'},502);
  if(res.status===429)return out({status:'RATE LIMITED'},502);
  if(!res.ok)return out({status:'SERVICE UNAVAILABLE',http_status:res.status},502);
  const data=await res.json();
  const models=Array.isArray(data.data)?data.data.filter((x:unknown)=>typeof x==='object'&&x!==null&&typeof (x as Record<string,unknown>).id==='string').map((x:Record<string,unknown>)=>x.id):[];
  if(!models.length)return out({status:'CONNECTION ERROR',detail:'No model IDs returned'},502);
  const selected=Deno.env.get('APINEX_MODEL_ID')||null;
  return out({status:'CONNECTED',available_models:models.slice(0,30),selected_model:selected,model_ready:Boolean(selected&&models.includes(selected)),note:'Catalog authentication verified; inference request and probability calibration not verified'});
 }catch{return out({status:'CONNECTION ERROR'},502)}finally{clearTimeout(timer)}
});
