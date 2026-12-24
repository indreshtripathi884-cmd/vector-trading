import { useEffect, useState } from 'react'
import { liveApi, LIVE_MODE } from './api'

export function useLiveAnalytics(enabled = true) {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    if (!LIVE_MODE || !enabled) return
    let dead = false
    const fetchOnce = async () => {
      setLoading(true)
      try {
        const a = await liveApi.analytics()
        if (!dead) setData(a)
      } catch {}
      setLoading(false)
    }
    fetchOnce()
    const id = window.setInterval(fetchOnce, 20000)
    return () => { dead = true; clearInterval(id) }
  }, [enabled])
  return { data, loading, live: LIVE_MODE }
}
