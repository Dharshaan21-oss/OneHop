# OneHop API reference

_Generated from the running app by `python -m scripts.generate_api_docs`. Interactive version: `/docs` (Swagger) and `/redoc`._

Base URL: `http://localhost:8000/api`. Send `Authorization: Bearer <access_token>` where **Auth** says yes. All errors look like `{"error": {"code": "...", "message": "..."}}`.

| Status | Meaning |
|---|---|
| 401 | missing, invalid or expired access token (call `/auth/refresh`) |
| 403 | you are a member but your role is not allowed to do this |
| 404 | not found, **or** you are not a member of that trip (existence is not revealed) |
| 409 | conflict (duplicate email, already invited, already settled...) |
| 422 | validation failed; `message` names the field |
| 429 | rate limited / too many failed logins |
| 502 | an external provider (maps, routing) failed; nothing was saved |

## auth

#### `POST /api/api/auth/signup`
Signup

- **Auth:** no
- **Parameters:** none
- **Request body:** `SignupIn` → `full_name` (string, required); `email` (string, required); `password` (string, required)
- **Success:** `201` → `UserOut`

#### `POST /api/api/auth/login`
Login

- **Auth:** no
- **Parameters:** none
- **Request body:** `LoginIn` → `email` (string, required); `password` (string, required)
- **Success:** `200` → `TokenOut`

#### `POST /api/api/auth/refresh`
Refresh

- **Auth:** no
- **Parameters:** none
- **Request body:** `RefreshIn` → `refresh_token` (string)
- **Success:** `200` → `TokenOut`

#### `POST /api/api/auth/logout`
Logout

- **Auth:** no
- **Parameters:** none
- **Request body:** `RefreshIn` → `refresh_token` (string)
- **Success:** `204` → `no body`

#### `POST /api/api/auth/logout-all`
Sign this account out on every device (all refresh tokens revoked). Access tokens still live up to 15 minutes.

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `204` → `no body`

#### `GET /api/api/auth/me`
Me

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `UserOut`

#### `POST /api/api/auth/forgot-password`
Forgot Password

- **Auth:** no
- **Parameters:** none
- **Request body:** `EmailIn` → `email` (string, required)
- **Success:** `202` → `-`

#### `POST /api/api/auth/reset-password`
Reset Password

- **Auth:** no
- **Parameters:** none
- **Request body:** `ResetIn` → `token` (string, required); `new_password` (string, required)
- **Success:** `204` → `no body`

#### `POST /api/api/auth/verify-email`
Verify Email

- **Auth:** no
- **Parameters:** none
- **Request body:** `TokenIn` → `token` (string, required)
- **Success:** `204` → `no body`

#### `POST /api/api/auth/resend-verification`
Resend Verification

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `202` → `-`

#### `GET /api/api/auth/providers`
Lets the frontend know which sign-in buttons will actually work.

- **Auth:** no
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

#### `GET /api/api/auth/google/login`
Google Login

- **Auth:** no
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

#### `GET /api/api/auth/google/callback`
Google Callback

- **Auth:** no
- **Parameters:** `code` (query), `state` (query), `error` (query)
- **Request body:** none
- **Success:** `200` → `-`

## destinations

#### `GET /api/api/destinations`
List Destinations

- **Auth:** no
- **Parameters:** `q` (query), `country` (query), `category` (query), `min_rating` (query), `max_budget` (query), `sort` (query), `page` (query), `page_size` (query)
- **Request body:** none
- **Success:** `200` → `Page_DestinationOut_`

#### `POST /api/api/destinations`
Create Destination

- **Auth:** yes
- **Parameters:** none
- **Request body:** `DestinationIn` → `slug` (string, required); `name` (string, required); `city` (string); `state_region` (string); `country` (string, required); `category` (string, required); `description` (string); `image_url` (string); `average_rating` (number); `estimated_budget` (number); `popularity_score` (number default 0); `latitude` (number); `longitude` (number)
- **Success:** `201` → `DestinationOut`

#### `GET /api/api/destinations/search`
Search

- **Auth:** no
- **Parameters:** `q` (query, required), `page` (query), `page_size` (query)
- **Request body:** none
- **Success:** `200` → `Page_DestinationOut_`

#### `GET /api/api/destinations/categories`
Categories

- **Auth:** no
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `list[string]`

#### `GET /api/api/destinations/{destination_id}`
Get Destination

- **Auth:** no
- **Parameters:** `destination_id` (path, required)
- **Request body:** none
- **Success:** `200` → `DestinationDetail`

#### `PATCH /api/api/destinations/{destination_id}`
Patch Destination

- **Auth:** yes
- **Parameters:** `destination_id` (path, required)
- **Request body:** `DestinationPatch` → `name` (string); `city` (string); `state_region` (string); `country` (string); `category` (string); `description` (string); `image_url` (string); `average_rating` (number); `estimated_budget` (number); `popularity_score` (number); `latitude` (number); `longitude` (number); `is_active` (boolean)
- **Success:** `200` → `DestinationOut`

#### `DELETE /api/api/destinations/{destination_id}`
Delete Destination

- **Auth:** yes
- **Parameters:** `destination_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

#### `GET /api/api/saved-places`
List Saved

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `list[SavedOut]`

#### `POST /api/api/saved-places`
Add Saved

- **Auth:** yes
- **Parameters:** none
- **Request body:** `SavedIn` → `destination_id` (string, required)
- **Success:** `201` → `SavedOut`

#### `DELETE /api/api/saved-places/{destination_id}`
Remove Saved

- **Auth:** yes
- **Parameters:** `destination_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

## finance

#### `POST /api/api/trips/{trip_id}/expenses`
Create Expense

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `ExpenseCreate` → `split_type` (string one of equal/custom); `participant_ids` (list[string]); `splits` (list[SplitShare]); `title` (string, required); `category` (string, required); `amount` (number | string, required); `paid_by` (string); `expense_date` (string); `notes` (string); `currency` (string default INR)
- **Success:** `201` → `ExpenseOut`

#### `GET /api/api/trips/{trip_id}/expenses`
List Expenses

- **Auth:** yes
- **Parameters:** `trip_id` (path, required), `category` (query), `paid_by` (query)
- **Request body:** none
- **Success:** `200` → `list[ExpenseOut]`

#### `GET /api/api/trips/{trip_id}/expenses/summary`
Expense Summary

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `200` → `ExpenseSummary`

#### `GET /api/api/expenses/{expense_id}`
Get Expense

- **Auth:** yes
- **Parameters:** `expense_id` (path, required)
- **Request body:** none
- **Success:** `200` → `ExpenseOut`

#### `PATCH /api/api/expenses/{expense_id}`
Patch Expense

- **Auth:** yes
- **Parameters:** `expense_id` (path, required)
- **Request body:** `ExpensePatch` → `title` (string); `category` (string); `amount` (number | string); `paid_by` (string); `expense_date` (string); `notes` (string); `split` (SplitSpec)
- **Success:** `200` → `ExpenseOut`

#### `DELETE /api/api/expenses/{expense_id}`
Delete Expense

- **Auth:** yes
- **Parameters:** `expense_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

#### `POST /api/api/expenses/{expense_id}/splits`
Replace Splits

- **Auth:** yes
- **Parameters:** `expense_id` (path, required)
- **Request body:** `SplitSpec` → `split_type` (string one of equal/custom); `participant_ids` (list[string]); `splits` (list[SplitShare])
- **Success:** `200` → `ExpenseOut`

#### `GET /api/api/expenses/{expense_id}/splits`
List Splits

- **Auth:** yes
- **Parameters:** `expense_id` (path, required)
- **Request body:** none
- **Success:** `200` → `list[SplitOut]`

#### `PATCH /api/api/expense-splits/{split_id}`
Patch Split

- **Auth:** yes
- **Parameters:** `split_id` (path, required)
- **Request body:** `SplitPatch` → `is_settled` (boolean, required)
- **Success:** `200` → `ExpenseOut`

#### `POST /api/api/expense-splits/{split_id}/settle`
Settle Split

- **Auth:** yes
- **Parameters:** `split_id` (path, required)
- **Request body:** none
- **Success:** `200` → `ExpenseOut`

#### `POST /api/api/trips/{trip_id}/bookings`
Create Booking

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `BookingIn` → `title` (string, required); `category` (string, required one of flight/hotel/transport/activity/other); `provider` (string); `booking_reference` (string); `amount` (number | string default 0); `currency` (string default INR); `booking_date` (string); `start_datetime` (string); `end_datetime` (string); `status` (string one of confirmed/pending/cancelled/completed); `provider_url` (string); `notes` (string)
- **Success:** `201` → `BookingOut`

#### `GET /api/api/trips/{trip_id}/bookings`
List Bookings

- **Auth:** yes
- **Parameters:** `trip_id` (path, required), `category` (query), `status` (query)
- **Request body:** none
- **Success:** `200` → `list[BookingOut]`

#### `GET /api/api/trips/{trip_id}/bookings/history`
Booking History

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `200` → `list[BookingOut]`

#### `GET /api/api/bookings/providers`
Which booking providers exist. Only 'internal' (record keeping) today: no real reservations are made.

- **Auth:** no
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

#### `POST /api/api/bookings/{booking_id}/cancel`
Cancel Booking

- **Auth:** yes
- **Parameters:** `booking_id` (path, required)
- **Request body:** none
- **Success:** `200` → `BookingOut`

#### `PATCH /api/api/bookings/{booking_id}`
Patch Booking

- **Auth:** yes
- **Parameters:** `booking_id` (path, required)
- **Request body:** `BookingPatch` → `title` (string); `category` (string); `provider` (string); `booking_reference` (string); `amount` (number | string); `booking_date` (string); `start_datetime` (string); `end_datetime` (string); `status` (string); `provider_url` (string); `notes` (string)
- **Success:** `200` → `BookingOut`

#### `DELETE /api/api/bookings/{booking_id}`
Delete Booking

- **Auth:** yes
- **Parameters:** `booking_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

## health

#### `GET /api/api/health`
Reports API + database status. Returns 503 if PostgreSQL is unreachable.

- **Auth:** no
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

## maps

#### `GET /api/api/maps/geocode`
Geocode

- **Auth:** yes
- **Parameters:** `q` (query, required), `limit` (query)
- **Request body:** none
- **Success:** `200` → `list[GeocodeHit]`

#### `GET /api/api/maps/route`
Route

- **Auth:** yes
- **Parameters:** `points` (query, required), `mode` (query)
- **Request body:** none
- **Success:** `200` → `RouteResult`

#### `GET /api/api/maps/reverse`
Reverse

- **Auth:** yes
- **Parameters:** `lat` (query, required), `lng` (query, required)
- **Request body:** none
- **Success:** `200` → `GeocodeHit`

#### `GET /api/api/maps/modes`
Travel modes the configured routing service can really calculate.

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `list[string]`

#### `POST /api/api/trips/{trip_id}/routes`
Save Route

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `TripRouteCreate` → `day_number` (integer, required); `route_name` (string); `travel_mode` (string one of driving/walking/cycling); `stops` (list[LatLng], required)
- **Success:** `201` → `TripRouteOut`

#### `GET /api/api/trips/{trip_id}/routes`
List Routes

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `200` → `list[TripRouteOut]`

#### `POST /api/api/trips/{trip_id}/routes/refresh`
Recalculate a day's saved route from the itinerary as it is NOW (after stops changed).

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `RouteRefreshIn` → `day_number` (integer, required); `travel_mode` (string one of driving/walking/cycling)
- **Success:** `200` → `TripRouteOut`

#### `DELETE /api/api/routes/{route_id}`
Delete Route

- **Auth:** yes
- **Parameters:** `route_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

## notifications

#### `GET /api/api/notifications`
List Notifications

- **Auth:** yes
- **Parameters:** `category` (query), `unread_only` (query), `page` (query), `page_size` (query)
- **Request body:** none
- **Success:** `200` → `Page_NotificationOut_`

#### `GET /api/api/notifications/unread-count`
Unread Count

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

#### `POST /api/api/notifications/read-all`
Read All

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `-`

#### `PATCH /api/api/notifications/{notification_id}/read`
Mark Read

- **Auth:** yes
- **Parameters:** `notification_id` (path, required)
- **Request body:** none
- **Success:** `200` → `NotificationOut`

#### `PATCH /api/api/notifications/{notification_id}/unread`
Mark Unread

- **Auth:** yes
- **Parameters:** `notification_id` (path, required)
- **Request body:** none
- **Success:** `200` → `NotificationOut`

#### `DELETE /api/api/notifications/{notification_id}`
Delete Notification

- **Auth:** yes
- **Parameters:** `notification_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

## recommendations

#### `GET /api/api/recommendations`
Latest stored run; if you have none yet, one is generated from your saved preferences.

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `RecommendationRunOut`

#### `POST /api/api/recommendations`
Run

- **Auth:** yes
- **Parameters:** none
- **Request body:** `RecommendationRequest` → `categories` (list[string]); `travel_styles` (list[string]); `activities` (list[string]); `budget` (number); `travellers` (integer default 1); `start_date` (string); `end_date` (string); `country` (string); `min_rating` (number); `strict_budget` (boolean default True); `limit` (integer default 12)
- **Success:** `201` → `RecommendationRunOut`

#### `GET /api/api/recommendations/runs/{run_id}`
A previous run and its stored results (only your own).

- **Auth:** yes
- **Parameters:** `run_id` (path, required)
- **Request body:** none
- **Success:** `200` → `RecommendationRunOut`

#### `GET /api/api/recommendations/history`
History

- **Auth:** yes
- **Parameters:** `limit` (query)
- **Request body:** none
- **Success:** `200` → `list[RecommendationRunSummary]`

## trips

#### `POST /api/api/trips`
Create Trip

- **Auth:** yes
- **Parameters:** none
- **Request body:** `TripCreate` → `name` (string, required); `destination_name` (string, required); `destination_id` (string); `destination_country` (string); `cover_image_url` (string); `start_date` (string, required); `end_date` (string, required); `total_budget` (number | string default 0); `currency` (string default INR); `description` (string)
- **Success:** `201` → `TripOut`

#### `GET /api/api/trips`
List Trips

- **Auth:** yes
- **Parameters:** `status` (query), `q` (query)
- **Request body:** none
- **Success:** `200` → `list[TripOut]`

#### `GET /api/api/trips/{trip_id}`
Get Trip

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `200` → `TripOut`

#### `PATCH /api/api/trips/{trip_id}`
Patch Trip

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `TripPatch` → `name` (string); `destination_name` (string); `destination_country` (string); `cover_image_url` (string); `start_date` (string); `end_date` (string); `total_budget` (number | string); `description` (string); `status` (string)
- **Success:** `200` → `TripOut`

#### `DELETE /api/api/trips/{trip_id}`
Delete Trip

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

#### `GET /api/api/trips/{trip_id}/members`
List Members

- **Auth:** yes
- **Parameters:** `trip_id` (path, required), `include_inactive` (query)
- **Request body:** none
- **Success:** `200` → `list[MemberOut]`

#### `POST /api/api/trips/{trip_id}/members/invite`
Invite

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `InviteIn` → `email` (string, required); `role` (string one of editor/viewer); `message` (string)
- **Success:** `201` → `MemberOut`

#### `PATCH /api/api/trips/{trip_id}/members/{member_id}`
Change Role

- **Auth:** yes
- **Parameters:** `trip_id` (path, required), `member_id` (path, required)
- **Request body:** `MemberPatch` → `role` (string, required one of editor/viewer)
- **Success:** `200` → `MemberOut`

#### `DELETE /api/api/trips/{trip_id}/members/{member_id}`
Remove Member

- **Auth:** yes
- **Parameters:** `trip_id` (path, required), `member_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

#### `GET /api/api/invitations`
My Invitations

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `list[InvitationOut]`

#### `POST /api/api/invitations/{invitation_id}/accept`
Accept

- **Auth:** yes
- **Parameters:** `invitation_id` (path, required)
- **Request body:** none
- **Success:** `200` → `MemberOut`

#### `POST /api/api/invitations/{invitation_id}/decline`
Decline

- **Auth:** yes
- **Parameters:** `invitation_id` (path, required)
- **Request body:** none
- **Success:** `200` → `MemberOut`

#### `GET /api/api/trips/{trip_id}/itinerary`
List Itinerary

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** none
- **Success:** `200` → `list[ItineraryOut]`

#### `POST /api/api/trips/{trip_id}/itinerary`
Add Item

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `ItineraryIn` → `day_number` (integer, required); `title` (string, required); `description` (string); `location_name` (string); `category` (string default sightseeing); `start_time` (string); `end_time` (string); `estimated_cost` (number | string default 0); `latitude` (number); `longitude` (number); `destination_id` (string)
- **Success:** `201` → `ItineraryOut`

#### `PATCH /api/api/trips/{trip_id}/itinerary/reorder`
Reorder

- **Auth:** yes
- **Parameters:** `trip_id` (path, required)
- **Request body:** `ReorderIn` → `items` (list[ReorderEntry], required)
- **Success:** `200` → `list[ItineraryOut]`

#### `PATCH /api/api/itinerary/{item_id}`
Patch Item

- **Auth:** yes
- **Parameters:** `item_id` (path, required)
- **Request body:** `ItineraryPatch` → `day_number` (integer); `title` (string); `description` (string); `location_name` (string); `category` (string); `start_time` (string); `end_time` (string); `estimated_cost` (number | string); `latitude` (number); `longitude` (number)
- **Success:** `200` → `ItineraryOut`

#### `DELETE /api/api/itinerary/{item_id}`
Delete Item

- **Auth:** yes
- **Parameters:** `item_id` (path, required)
- **Request body:** none
- **Success:** `204` → `no body`

## users

#### `GET /api/api/users/me`
Get Me

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `UserOut`

#### `PATCH /api/api/users/me`
Update Me

- **Auth:** yes
- **Parameters:** none
- **Request body:** `ProfileUpdate` → `full_name` (string); `phone` (string); `country` (string); `bio` (string); `profile_image_url` (string)
- **Success:** `200` → `UserOut`

#### `GET /api/api/users/me/preferences`
Get Preferences

- **Auth:** yes
- **Parameters:** none
- **Request body:** none
- **Success:** `200` → `PreferencesOut`

#### `PATCH /api/api/users/me/preferences`
Update Preferences

- **Auth:** yes
- **Parameters:** none
- **Request body:** `PreferencesUpdate` → `preferred_categories` (list[string]); `preferred_travel_styles` (list[string]); `preferred_climate` (string); `preferred_currency` (string); `default_budget` (number); `trip_updates_enabled` (boolean); `expense_alerts_enabled` (boolean); `invitations_enabled` (boolean); `booking_alerts_enabled` (boolean); `marketing_emails_enabled` (boolean)
- **Success:** `200` → `PreferencesOut`

#### `POST /api/api/users/me/change-password`
Change Password

- **Auth:** yes
- **Parameters:** none
- **Request body:** `ChangePasswordIn` → `current_password` (string, required); `new_password` (string, required)
- **Success:** `204` → `no body`

## Live updates (WebSocket)

`ws://localhost:8000/api/ws` (not part of OpenAPI). JSON messages:

1. client sends `{"type":"auth","token":"<access token>"}` as the **first** message (within 5 s); server answers `{"type":"auth.ok"}`. The token is never put in the URL.
2. client sends `{"type":"subscribe","trip_id":"<uuid>"}`; allowed only for **accepted** members. Answer: `{"type":"subscribed"}` or `{"type":"error","code":"forbidden"}`. Also `unsubscribe` and `ping` (→ `pong`).
3. server pushes small hints: `trip.updated`, `trip.deleted`, `itinerary.changed`, `expense.changed`, `booking.changed`, `member.changed`, `route.changed` (each with `trip_id`, `actor_id`, `at`) and, on your own channel, `notification.created` / `invitation.created`.
4. close codes: `4401` bad/expired token or no auth, `4429` too many connections for this user, `1008` request from a foreign website (Origin check).
Events carry no data; re-fetch with the normal REST endpoint (permissions are enforced there). Removed members stop receiving a trip's events immediately.
