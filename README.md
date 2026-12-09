# OneHop (frontend)
```powershell
npm install
Copy-Item .env.example .env.local      # NEXT_PUBLIC_API_URL=http://localhost:8000/api
npm run dev                            # http://localhost:3000  (start the backend first)
npm run build                          # production build
npm run test:ui                        # UI workflow test (needs the backend on :8000 using the TEST database; see backend README)
```
All data comes from the FastAPI backend (PostgreSQL). Nothing persistent is stored in localStorage: the access token lives in memory and the session is restored from an HttpOnly cookie. Live updates arrive over a WebSocket.
- `services/*.service.ts` call the API and map responses to `types/index.ts`; `services/live.service.ts` is the WebSocket client.
- `providers/AppProvider.tsx` caches server data and owns auth/live state; `hooks/useTrip.ts` loads a trip and refreshes it when another member changes it.
- `e2e-ui/` UI workflow test (jsdom); `scripts/e2e.ts` service-layer journey.
- Not connected to a backend feature: trip *travel type*, *interests* and *expected travellers* on the Create Trip form (no database columns yet; see backend README section 8).
