import { useEffect, useRef, useState } from 'react'
import StationPicker from './StationPicker'
import type { Station } from './StationPicker'

type JourneyStop = {
  id: string
  name: string
}

type TrainLeg = {
  kind: 'train'
  line: string
  towards: string | null
  stops: JourneyStop[]
}

type WalkingLeg = {
  kind: 'walk'
  stops: JourneyStop[]
}

type JourneyLeg = TrainLeg | WalkingLeg

type Journey = {
  station_ids: string[]
  total_seconds: number
  transfer_count: number
  stops: JourneyStop[]
  legs: JourneyLeg[]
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

function formatLineName(line: string) {
  return line.toLowerCase().replace(/\b\w/g, (char) => char.toUpperCase())
}

function sameJourney(a: Journey | null, b: Journey | null) {
  if (!a || !b) return false
  if (a.total_seconds !== b.total_seconds || a.transfer_count !== b.transfer_count) {
    return false
  }
  if (a.legs.length !== b.legs.length) return false

  return a.legs.every((leg, index) => {
    const other = b.legs[index]
    if (leg.kind !== other.kind || leg.stops.length !== other.stops.length) return false
    if (leg.kind === 'train' && other.kind === 'train') {
      if (leg.line !== other.line || leg.towards !== other.towards) return false
    }
    return leg.stops.every((stop, stopIndex) => stop.id === other.stops[stopIndex].id)
  })
}

function JourneyDetails({ journey }: { journey: Journey | null }) {
  if (!journey) return <p>No route found.</p>

  return (
    <div>
      <p>{journeySummary(journey)}</p>
      {journey.legs.length > 0 && (
        <ol>
          {journey.legs.map((leg, index) => {
            const first = leg.stops[0]
            const last = leg.stops[leg.stops.length - 1]
            if (!first || !last) return null

            if (leg.kind === 'walk') {
              return (
                <li key={`${leg.kind}-${first.id}-${last.id}-${index}`}>
                  Walk: {first.name} → {last.name}
                </li>
              )
            }

            const stopCount = leg.stops.length - 1
            const stopLabel = stopCount === 1 ? 'stop' : 'stops'
            const direction = leg.towards ? ` towards ${leg.towards}` : ''

            return (
              <li key={`${leg.kind}-${leg.line}-${first.id}-${last.id}-${index}`}>
                <details open>
                  <summary>
                    <strong>
                      {formatLineName(leg.line)} Line{direction}
                    </strong>
                    : {first.name} → {last.name} ({stopCount} {stopLabel})
                  </summary>
                  <ul>
                    {leg.stops.map((stop, stopIndex) => (
                      <li key={`${stop.id}-${stopIndex}`}>{stop.name}</li>
                    ))}
                  </ul>
                </details>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}

const EXAMPLE_FROM: Station = { id: '58', name: 'Green Park', lines: [] }
const EXAMPLE_TO: Station = { id: '137', name: 'Tughlakabad Station', lines: [] }

function setRouteUrl(originId: string, destinationId: string) {
  const params = new URLSearchParams({ from: originId, to: destinationId })
  window.history.replaceState(null, '', `${window.location.pathname}?${params}`)
}

function clearRouteUrl() {
  window.history.replaceState(null, '', window.location.pathname)
}

async function fetchJourneys(
  originId: string,
  destinationId: string,
  signal: AbortSignal,
): Promise<JourneyComparison> {
  const params = new URLSearchParams({
    origin_id: originId,
    destination_id: destinationId,
  })
  const response = await fetch(`/journeys?${params}`, { signal })
  if (!response.ok) throw new Error('Journey search failed')
  return response.json()
}

export default function App() {
  const [from, setFrom] = useState<Station | null>(null)
  const [to, setTo] = useState<Station | null>(null)
  const [journeys, setJourneys] = useState<JourneyComparison | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copyStatus, setCopyStatus] = useState<'idle' | 'copied' | 'error'>('idle')
  const activeRequest = useRef<AbortController | null>(null)
  const copyTimer = useRef<number | null>(null)

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const originId = params.get('from')
    const destinationId = params.get('to')
    if (!originId || !destinationId) {
      return () => {
        activeRequest.current?.abort()
        if (copyTimer.current !== null) window.clearTimeout(copyTimer.current)
      }
    }

    const controller = new AbortController()
    activeRequest.current = controller

    async function loadSharedRoute() {
      setLoading(true)
      setError('')

      try {
        const results = await fetchJourneys(originId!, destinationId!, controller.signal)
        if (controller.signal.aborted) return

        const stops = (results.fastest ?? results.fewest_transfers)?.stops
        if (stops && stops.length > 0) {
          const origin = stops[0]
          const destination = stops[stops.length - 1]
          setFrom({ id: origin.id, name: origin.name, lines: [] })
          setTo({ id: destination.id, name: destination.name, lines: [] })
        }
        setJourneys(results)
      } catch {
        if (!controller.signal.aborted) {
          setError('Could not load the shared route. Try again.')
        }
      } finally {
        if (activeRequest.current === controller) {
          activeRequest.current = null
          setLoading(false)
        }
      }
    }

    void loadSharedRoute()
    return () => {
      controller.abort()
      activeRequest.current?.abort()
      activeRequest.current = null
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current)
    }
  }, [])

  function clearCopyStatus() {
    if (copyTimer.current !== null) {
      window.clearTimeout(copyTimer.current)
      copyTimer.current = null
    }
    setCopyStatus('idle')
  }

  function clearJourneys() {
    activeRequest.current?.abort()
    activeRequest.current = null
    setJourneys(null)
    setLoading(false)
    setError('')
    clearCopyStatus()
    clearRouteUrl()
  }

  async function copyLink() {
    clearCopyStatus()
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopyStatus('copied')
    } catch {
      setCopyStatus('error')
    }
    copyTimer.current = window.setTimeout(() => {
      setCopyStatus('idle')
      copyTimer.current = null
    }, 2000)
  }

  function swapStations() {
    setFrom(to)
    setTo(from)
    clearJourneys()
  }

  async function loadRoute(origin: Station, destination: Station) {
    if (activeRequest.current) return

    const controller = new AbortController()
    activeRequest.current = controller
    setLoading(true)
    setJourneys(null)
    setError('')
    clearCopyStatus()

    try {
      const results = await fetchJourneys(origin.id, destination.id, controller.signal)
      if (!controller.signal.aborted) {
        setJourneys(results)
        setRouteUrl(origin.id, destination.id)
      }
    } catch {
      if (!controller.signal.aborted) setError('Could not find a route. Try again.')
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null
        setLoading(false)
      }
    }
  }

  function findRoute() {
    if (!from || !to) return
    void loadRoute(from, to)
  }

  function tryExample() {
    clearJourneys()
    setFrom(EXAMPLE_FROM)
    setTo(EXAMPLE_TO)
    void loadRoute(EXAMPLE_FROM, EXAMPLE_TO)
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
        type="button"
        disabled={!from || !to}
        onClick={swapStations}
      >
        Swap
      </button>

      <button
        type="button"
        onClick={tryExample}
      >
        Try example
      </button>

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
          {(journeys.fastest || journeys.fewest_transfers) && (
            <button type="button" onClick={copyLink}>
              {copyStatus === 'copied'
                ? 'Link copied'
                : copyStatus === 'error'
                  ? 'Could not copy'
                  : 'Copy link'}
            </button>
          )}
          {!journeys.fastest && !journeys.fewest_transfers ? (
            <p>No route found.</p>
          ) : sameJourney(journeys.fastest, journeys.fewest_transfers) ? (
            <>
              <h2>Fastest &amp; Fewest Transfers Route</h2>
              <JourneyDetails journey={journeys.fastest} />
            </>
          ) : (
            <>
              <h2>Fastest Route</h2>
              <JourneyDetails journey={journeys.fastest} />
              <h2>Fewest Transfers Route</h2>
              <JourneyDetails journey={journeys.fewest_transfers} />
            </>
          )}
        </section>
      )}
    </main>
  )
}
