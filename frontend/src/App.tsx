import { useEffect, useRef, useState } from 'react'
import StationPicker from './StationPicker'
import type { Station } from './StationPicker'

type Journey = {
  station_ids: string[]
  total_seconds: number
  transfer_count: number
}

type JourneyComparison = {
  fastest: Journey | null
  fewest_transfers: Journey | null
}

function journeySummary(journey: Journey | null) {
  if (!journey) return 'No route found.'

  const minutes = Math.floor(journey.total_seconds / 60)
  const seconds = journey.total_seconds % 60
  const time = seconds === 0 ? `${minutes} min` : `${minutes} min ${seconds} sec`
  const transferLabel = journey.transfer_count === 1 ? 'transfer' : 'transfers'
  return `${time} · ${journey.transfer_count} ${transferLabel}`
}

export default function App() {
  const [from, setFrom] = useState<Station | null>(null)
  const [to, setTo] = useState<Station | null>(null)
  const [journeys, setJourneys] = useState<JourneyComparison | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const activeRequest = useRef<AbortController | null>(null)

  useEffect(() => () => activeRequest.current?.abort(), [])

  function clearJourneys() {
    activeRequest.current?.abort()
    activeRequest.current = null
    setJourneys(null)
    setLoading(false)
    setError('')
  }

  async function findRoute() {
    if (!from || !to || activeRequest.current) return

    const controller = new AbortController()
    activeRequest.current = controller
    setLoading(true)
    setJourneys(null)
    setError('')

    try {
      const params = new URLSearchParams({
        origin_id: from.id,
        destination_id: to.id,
      })
      const response = await fetch(`/journeys?${params}`, {
        signal: controller.signal,
      })
      if (!response.ok) throw new Error('Journey search failed')

      const results: JourneyComparison = await response.json()
      if (!controller.signal.aborted) setJourneys(results)
    } catch {
      if (!controller.signal.aborted) setError('Could not find a route. Try again.')
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null
        setLoading(false)
      }
    }
  }

  return (
    <main>
      <h1>Metro Routes</h1>
      <StationPicker
        label="From"
        selected={from}
        onSelect={(station) => {
          setFrom(station)
          clearJourneys()
        }}
      />
      <StationPicker
        label="To"
        selected={to}
        onSelect={(station) => {
          setTo(station)
          clearJourneys()
        }}
      />

      <button
        className="find-route"
        type="button"
        disabled={!from || !to || loading}
        onClick={findRoute}
      >
        {loading ? 'Finding route…' : 'Find route'}
      </button>

      {error && <p role="alert">{error}</p>}
      {journeys && (
        <section aria-label="Journey results" aria-live="polite">
          <h2>Fastest</h2>
          <p>{journeySummary(journeys.fastest)}</p>
          <h2>Fewest Transfers</h2>
          <p>{journeySummary(journeys.fewest_transfers)}</p>
        </section>
      )}
    </main>
  )
}
