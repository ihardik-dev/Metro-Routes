import { useState } from 'react'
import StationPicker from './StationPicker'
import type { Station } from './StationPicker'

export default function App() {
  const [from, setFrom] = useState<Station | null>(null)
  const [to, setTo] = useState<Station | null>(null)

  return (
    <main>
      <h1>Metro Routes</h1>
      <StationPicker label="From" selected={from} onSelect={setFrom} />
      <StationPicker label="To" selected={to} onSelect={setTo} />
    </main>
  )
}
