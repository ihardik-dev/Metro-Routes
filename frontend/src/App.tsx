import { useEffect, useState } from 'react'

type Station = {
  id: string
  name: string
  lines: string[]
}

export default function App() {
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState<Station[] | null>(null)
  const [selected, setSelected] = useState<Station | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const text = query.trim()
    if (text.length < 2 || selected) return

    const controller = new AbortController()

    async function searchStations() {
      try {
        const params = new URLSearchParams({ q: text })
        const response = await fetch(`/stations?${params}`, {
          signal: controller.signal,
        })

        if (!response.ok) throw new Error('Station search failed')

        const stations: Station[] = await response.json()
        if (!controller.signal.aborted) setSuggestions(stations)
      } catch {
        if (!controller.signal.aborted) {
          setError('Could not load stations. Try again.')
        }
      }
    }

    void searchStations()
    return () => controller.abort()
  }, [query, selected])

  return (
    <main>
      <h1>Metro Routes</h1>

      <label htmlFor="from-station">From</label>
      <input
        id="from-station"
        value={selected?.name ?? query}
        autoComplete="off"
        onChange={(event) => {
          setQuery(event.target.value)
          setSelected(null)
          setSuggestions(null)
          setError('')
        }}
      />

      {error && <p role="alert">{error}</p>}

      {!selected && suggestions?.length === 0 && <p>No stations found.</p>}

      {!selected && suggestions && suggestions.length > 0 && (
        <ul>
          {suggestions.map((station) => (
            <li key={station.id}>
              <button type="button" onClick={() => setSelected(station)}>
                {station.name} · {station.lines.join(', ')}
              </button>
            </li>
          ))}
        </ul>
      )}

      {selected && <p>Selected: {selected.name}</p>}
    </main>
  )
}