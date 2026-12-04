'use client'
import { useEffect } from 'react'
import { MapContainer, TileLayer, CircleMarker, Polyline, Popup, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
export type Stop = { id: string; name: string; desc: string; pos: [number, number] }
function Fly({ to }: { to: [number, number] | null }) { const m = useMap(); useEffect(() => { if (to) m.flyTo(to, 13) }, [to, m]); return null }
export default function MapView({ stops, focus }: { stops: Stop[]; focus: [number, number] | null }) {
  return (
    <MapContainer center={stops[0]?.pos ?? [15.4, 73.9]} zoom={10} className="h-full w-full">
      <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap contributors" />
      <Polyline positions={stops.map(s => s.pos)} pathOptions={{ color: '#3498DB', dashArray: '8 8' }} />
      {stops.map((s, i) => <CircleMarker key={s.id} center={s.pos} radius={10} pathOptions={{ color: '#174A70', fillColor: '#5DADEB', fillOpacity: 1 }}><Popup><b>{i + 1}. {s.name}</b><br />{s.desc}</Popup></CircleMarker>)}
      <Fly to={focus} />
    </MapContainer>
  )
}
