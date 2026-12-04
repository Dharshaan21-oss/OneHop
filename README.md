# OneHop (frontend)
```
npm install
cp .env.example .env.local
npm run dev    # http://localhost:3000
```
Data flows: page → `services/*` → `data/mock-data`. Replace service bodies with `api()` calls (see `services/api-client.ts`) to connect a backend.
Expense maths lives in `lib/expenses.ts`.
