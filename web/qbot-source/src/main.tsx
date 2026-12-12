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

createRoot(document.getElementById('root')!).render(<App />)
