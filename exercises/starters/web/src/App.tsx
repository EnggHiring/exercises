import { useEffect, useState } from 'react'

type Health = 'checking' | 'up' | 'down'

// The home page: checks that the API is running. Build the app from here.
export default function App() {
  const [health, setHealth] = useState<Health>('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    fetch('/api/health')
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((body) => { if (!cancelled) setHealth(body.status === 'ok' ? 'up' : 'down') })
      .catch(() => { if (!cancelled) setHealth('down') })
    return () => { cancelled = true }
  }, [attempt])

  return (
    <main>
      <h1>Order Desk</h1>
      {health === 'checking' && <p>Checking the API…</p>}
      {health === 'up' && <p role="status">The API is up.</p>}
      {health === 'down' && (
        <div role="alert">
          <p>Can't reach the API on port 8080. Start it first, then try again.</p>
          <button onClick={() => { setHealth('checking'); setAttempt((a) => a + 1) }}>Try again</button>
        </div>
      )}
    </main>
  )
}
