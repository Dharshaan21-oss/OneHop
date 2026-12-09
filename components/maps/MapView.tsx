'use client'
import { useEffect } from 'react'
import { MapContainer, TileLayer, CircleMarker, Polyline, Popup, useMap, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
export type Stop = { id: string; name: string; desc: string; pos: [number, number] }
function Fit({ stops, focus }: { stops: Stop[]; focus: [number, number] | null }) {
  const m = useMap()
  useEffect(() => { if (focus) m.flyTo(focus, 13); else if (stops.length > 1) m.fitBounds(stops.map(s => s.pos), { padding: [40, 40] }); else if (stops.length === 1) m.setView(stops[0].pos, 12) }, [stops, focus, m])
  return null
}
function Clicks({ onClick }: { onClick?: (lat: number, lng: number) => void }) { useMapEvents({ click: e => onClick?.(e.latlng.lat, e.latlng.lng) }); return null }
/** `route` is a REAL road route from the routing service. Without one we draw only markers, never a fake line. */
export default function MapView({ stops, focus, route, onMapClick }: { stops: Stop[]; focus: [number, number] | null; route: [number, number][] | null; onMapClick?: (lat: number, lng: number) => void }) {
  return (
    <MapContainer center={stops[0]?.pos ?? [20.59, 78.96]} zoom={stops.length ? 10 : 4} className="h-full w-full">
      <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap contributors" />
      {route && <Polyline positions={route} pathOptions={{ color: '#3498DB', weight: 5 }} />}
      {stops.map((s, i) => <CircleMarker key={s.id} center={s.pos} radius={10} pathOptions={{ color: '#174A70', fillColor: '#5DADEB', fillOpacity: 1 }}><Popup><b>{i + 1}. {s.name}</b><br />{s.desc}</Popup></CircleMarker>)}
      <Fit stops={stops} focus={focus} /><Clicks onClick={onMapClick} />
    </MapContainer>
  )
}
