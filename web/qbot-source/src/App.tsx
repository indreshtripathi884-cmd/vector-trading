import { useEffect, useState } from 'react'
import {
  Bell,
  CandlestickChart,
  ChartPie,
  CheckCheck,
  ChevronRight,
  Clock3,
  List,
  Plus,
  Star,
  X,
} from 'lucide-react'
import { useDrawings } from './ChartStudies'
import { initialMarket, type Market } from './data'
import { AssetPicker, IconButton, Logo, Modal, Pulse, usePreference, type Watch } from './ui'
import { SignalPanel, Statistics } from './Overview'
import { ProfileButton, ProfileEditor, useProfile } from './Profile'
import { Predictions } from './Predictions'
import MarketChart, { initialChart } from './MarketChart'
import { LIVE_MODE } from './live/api'
import { HistoryCard } from './History'
import { Analytics, Watchlist } from './Reports'
import profileFallback from './assets/profile.png'
import { CloneHeader, CloneBottomBar } from './VideoCloneLayout'

const pages = [
  { id: 'prediction', label: 'AI Prediction', icon: Pulse },
  { id: 'chart', label: 'Chart', icon: CandlestickChart },
  { id: 'history', label: 'History', icon: Clock3 },
  { id: 'analytics', label: 'Analytics', icon: ChartPie },
  { id: 'watchlist', label: 'Watchlist', icon: Star },
] as const

type Page = (typeof pages)[number]['id']
type Overlay = 'assets' | 'notifications' | 'navigation' | 'profile' | null
const currentPage = (): Page => pages.find((t) => t.id === location.hash.slice(1))?.id || 'prediction'

type NavigationProps = { page: Page; navigate: (page: Page) => void; drawer?: boolean }
function Navigation({ page, navigate, drawer }: NavigationProps) {
  return (
    <nav
      className={drawer ? 'drawer-links' : 'page-nav'}
      aria-label={drawer ? 'Menu links' : 'Main navigation'}
    >
      {pages.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          type="button"
          aria-current={page === id ? 'page' : undefined}
          onClick={() => navigate(id)}
        >
          <Icon size={21} />
          <span>{label}</span>
          {drawer && <ChevronRight size={17} />}
        </button>
      ))}
    </nav>
  )
}

function Notifications({
  read,
  markRead,
  close,
  openHistory,
}: {
  read: boolean
  markRead: () => void
  close: () => void
  openHistory: () => void
}) {
  return (
    <Modal className="notifications" name="Notifications" close={close}>
      <div className="notification-content">
        <div className="modal-heading">
          <h2>Notifications</h2>
          <IconButton label="Close notifications" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="notice-item">
          <span className="notice-icon positive" style={{ background:'rgba(32,228,154,0.18)', color:'#1de9a6' }}>
            <span style={{ width:8, height:8, background:'#1de9a6', borderRadius:'50%', display:'inline-block', boxShadow:'0 0 6px #1de9a6' }} />
          </span>
          <div>
            <strong>Live feed active</strong>
            <p>
              Chart moves with live 2s ticks (OTC simulated when backend has no isolated feed). Predictions use real model; abstain = risk control.
            </p>
          </div>
          {!read && <i className="unread" />}
        </div>
        <button type="button" className="notice-item" onClick={openHistory}>
          <span className="notice-icon positive">
            <CandlestickChart size={20} />
          </span>
          <div>
            <strong>EUR/USD · Saved win</strong>
            <p>
              09:30 AM <span className="positive">+12.8 Pips</span>
            </p>
          </div>
          <ChevronRight size={16} />
        </button>
        <button type="button" disabled={read} onClick={markRead} className="text-action read-notices">
          <CheckCheck size={16} />
          {read ? 'All caught up' : 'Mark all as read'}
        </button>
      </div>
    </Modal>
  )
}

export default function App() {
  const profileSettings = useProfile()
  const openProfile = () => setOverlay('profile')
  const [page, setPage] = useState<Page>(currentPage)
  const [overlay, setOverlay] = useState<Overlay>(null)
  const [market, setMarket] = useState(initialMarket)
  const [options, setOptions] = useState(initialChart)
  const [pairs, setPairs] = usePreference<string[]>('watchlist', [])
  const [read, markRead] = usePreference('notifications-read', false)
  const openAssets = () => setOverlay('assets')
  const close = () => setOverlay(null)
  const watch: Watch = {
    pairs,
    toggle: (pair) =>
      setPairs((previous) =>
        previous.includes(pair) ? previous.filter((p) => p !== pair) : [...previous, pair],
      ),
  }
  const navigate = (next: Page) => {
    close()
    if (next !== page) location.hash = next
    setPage(next)
    window.scrollTo(0, 0)
  }
  useEffect(() => {
    const sync = () => {
      setPage(currentPage())
      setOverlay(null)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])
  const selectMarket = (next: Market) => {
    setMarket(next)
    close()
  }
  const viewMarket = (next: Market) => {
    selectMarket(next)
    navigate('prediction')
  }
  const drawings = useDrawings(market.pair, options.interval)
  const chart = <MarketChart {...{ market, watch, openAssets, options, setOptions, drawings }} />
  const isClonePage = page === 'prediction' || page === 'chart'
  return (
    <div className="phone-outer">
    <div className="phone-frame">
    <div className="phone-screen">
    <Predictions market={market} showing={page === 'prediction' || page === 'chart'}>
      {isClonePage && <div className="clone-shell-top"><CloneHeader market={market} onMarketPick={openAssets} /></div>}
      {!isClonePage && <header className="top-bar">
        <div className="shell header-inner">
          <div className="header-left">
            <button
              type="button"
              className="home-button"
              aria-label="Q bot home"
              aria-description="Q bot by Qpoxy"
              onClick={() => navigate('prediction')}
            >
              <Logo />
            </button>
          </div>
          <div className="desktop-nav-wrap">
            <Navigation page={page} navigate={navigate} />
          </div>
          <div className="header-actions">
            <span className="paused-status" title={LIVE_MODE ? "Live feed — Supabase + Railway (auto-refresh)" : "The signal timer runs. Quotes and candles stay fixed."} style={{ background: LIVE_MODE ? 'rgba(32,228,154,0.18)' : undefined, color: LIVE_MODE ? '#1de9a6' : undefined, borderColor: LIVE_MODE ? 'rgba(32,228,154,0.3)' : undefined, display:'inline-flex', alignItems:'center', gap:6 }}>
              <span style={{ width:8, height:8, borderRadius:'50%', background: LIVE_MODE ? '#1de9a6' : 'currentColor', boxShadow: LIVE_MODE ? '0 0 8px #1de9a6' : 'none', display:'inline-block' }} />
              <span>{LIVE_MODE ? "Live" : "Market paused"}</span>
            </span>
            <IconButton
              label="Notifications"
              className="notify"
              aria-haspopup="dialog"
              onClick={() => setOverlay('notifications')}
            >
              <Bell size={23} />
              {!read && <i className="unread" />}
            </IconButton>
            <button type="button" className="header-profile" onClick={openProfile} aria-label="Open profile">
              <span className="hdr-avatar">
                <img src={profileSettings.profile.image || profileFallback} alt="" draggable={false} />
              </span>
              <span className="hdr-name">{profileSettings.profile.name || 'Profile'}</span>
            </button>
          </div>
        </div>
      </header>}
      <div className="mobile-dock" aria-label="Primary">
        <nav className="page-nav mobile-nav" aria-label="Main navigation">
          {pages.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              aria-current={page === id ? 'page' : undefined}
              aria-label={label}
              onClick={() => navigate(id)}
            >
              <Icon size={21} />
            </button>
          ))}
        </nav>
        <button type="button" className="dock-fab" aria-label="Add" onClick={openAssets}>
          <Plus size={20} strokeWidth={2.4} />
        </button>
      </div>
        <main className={`shell workspace page-${page}`}>
          <h1 className="sr-only">{pages.find((tab) => tab.id === page)?.label} · Q bot by Qpoxy</h1>
          {page === 'prediction' && (
            <>
              <div className="trading-grid clone-main">
                {chart}
                <div className="clone-prediction-row"><SignalPanel /></div>
              </div>
              <div className="clone-stats"><Statistics /></div>
              <CloneBottomBar market={market} />
              <HistoryCard
                recentFor={market.pair}
                selectMarket={viewMarket}
                showAll={() => navigate('history')}
              />
            </>
          )}
          {page === 'chart' && (
            <>
              {chart}
              <CloneBottomBar market={market} />
              <SignalPanel horizontal />
            </>
          )}
          {page === 'history' && (
            <>
              <Statistics />
              <HistoryCard selectMarket={viewMarket} />
            </>
          )}
          {page === 'analytics' && (
            <>
              <Statistics />
              <Analytics selectMarket={viewMarket} />
            </>
          )}
          {page === 'watchlist' && <Watchlist watch={watch} selectMarket={viewMarket} />}
        </main>
      {overlay === 'profile' && <ProfileEditor {...profileSettings} close={close} />}
      {overlay === 'assets' && (
        <AssetPicker
          {...{ market, watch, close }}
          selectMarket={page === 'chart' || page === 'prediction' ? selectMarket : viewMarket}
        />
      )}
      {overlay === 'notifications' && (
        <Notifications
          {...{ read, close }}
          markRead={() => markRead(true)}
          openHistory={() => navigate('history')}
        />
      )}
      {overlay === 'navigation' && (
        <Modal className="drawer" name="Menu" close={close}>
          <div className="drawer-content">
            <div className="modal-heading">
              <Logo />
              <IconButton label="Close menu" onClick={close}>
                <X />
              </IconButton>
            </div>
            <ProfileButton profile={profileSettings.profile} open={openProfile} drawer />
            <Navigation page={page} navigate={navigate} drawer />
            <div className="drawer-links drawer-extra">
              <button type="button" onClick={openAssets}>
                <List size={20} />
                Assets
                <ChevronRight size={17} />
              </button>
              <button type="button" onClick={() => setOverlay('notifications')}>
                <Bell size={20} />
                Notifications
                <ChevronRight size={17} />
              </button>
            </div>
          </div>
        </Modal>
      )}
      <footer style={{ textAlign:'center', padding:'10px 12px 28px', fontSize:10, color:'rgba(255,255,255,0.35)', letterSpacing:'0.02em' }}>
        Build <strong style={{ color:'rgba(255,255,255,0.55)' }}>54ce677</strong> • NEON OTC • {new Date().toLocaleString('en-IN', { timeZone:'Asia/Kolkata' })} IST • <span style={{ color:'#0ecb81' }}>● LIVE</span>
      </footer>
    </Predictions>
    </div>
    <div className="phone-notch" aria-hidden />
    </div>
    </div>
  )
}