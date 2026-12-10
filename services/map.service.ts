import { api, json } from './api-client'

export type GeocodeHit = { display_name: string; latitude: number; longitude: number }
export type RoadRoute = { source: string; is_real_road_route: boolean; distance_meters: number; duration_seconds: number; geojson: { coordinates: [number, number][] }; legs: { distance_meters: number; duration_seconds: number }[] }

export const geocode = (q: string) => api<GeocodeHit[]>(`/maps/geocode?q=${encodeURIComponent(q)}&limit=5`)
/** Real road route from the backend routing provider (OSRM). Throws ApiError if the provider is unavailable. */
export const roadRoute = (points: [number, number][]) => api<RoadRoute>(`/maps/route?points=${points.map(p => p.join(',')).join(';')}&mode=driving`)
export const saveRoute = (tripId: string, day: number, name: string, points: [number, number][]) =>
  api(`/trips/${tripId}/routes`, { method: 'POST', body: json({ day_number: day, route_name: name, travel_mode: 'driving', stops: points.map(([latitude, longitude]) => ({ latitude, longitude })) }) })

export const reverseGeocode = (lat: number, lng: number) => api<GeocodeHit>(`/maps/reverse?lat=${lat}&lng=${lng}`)
export const routingModes = () => api<string[]>('/maps/modes').catch(() => ['driving'])
export type SavedRoute = { id: string; day_number: number; travel_mode: string | null; distance_meters: number | null; duration_seconds: number | null; is_stale: boolean }
export const listRoutes = (tripId: string) => api<SavedRoute[]>(`/trips/${tripId}/routes`)
export const refreshRoute = (tripId: string, day: number, mode = 'driving') => api<SavedRoute>(`/trips/${tripId}/routes/refresh`, { method: 'POST', body: json({ day_number: day, travel_mode: mode }) })
