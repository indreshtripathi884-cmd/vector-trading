try { localStorage.setItem('vektor_live','1') } catch {}
import { createRoot } from 'react-dom/client'
import App from './App'
import './styles/base.css'
import './styles/dashboard.css'
import './styles/records.css'
import './styles/dialogs.css'
import './styles/portrait.css'
import './styles/qbot.css'
import './styles/charting.css'
import './styles/clone.css'
import './styles/flat.css'

function showErr(msg: string, stack?: string){
  const fn = (window as any).__bootError
  if(fn) fn(msg, stack)
  else { document.body.innerHTML = '<pre style="padding:20px;color:#ff6b6b;background:#080b12;min-height:100vh;white-space:pre-wrap">'+msg+'</pre>' }
}

try {
  const el = document.getElementById('root')
  if(!el) throw new Error('root not found')
  const loader = document.getElementById('boot-loader')
  createRoot(el).render(<App />)
  // hide loader after mount
  setTimeout(()=>{ if(loader) loader.style.display='none' }, 300)
} catch(e: any){
  showErr(e?.message||String(e), e?.stack)
}
