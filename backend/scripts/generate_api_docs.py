"""Writes docs/API.md from the app's own OpenAPI description, so the reference can never drift from the code.
Run:  python -m scripts.generate_api_docs
"""
from pathlib import Path

from app.main import app

spec = app.openapi()
schemas = spec.get("components", {}).get("schemas", {})


def ref_name(s: dict | None) -> str:
    if not s:
        return "-"
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if s.get("type") == "array":
        return f"list[{ref_name(s.get('items'))}]"
    if "anyOf" in s:
        return " | ".join(ref_name(x) for x in s["anyOf"] if x.get("type") != "null")
    return s.get("type", "object")


def fields(name: str) -> str:
    sc = schemas.get(name, {})
    req = set(sc.get("required", []))
    out = []
    for k, v in sc.get("properties", {}).items():
        t = ref_name(v) if ("$ref" in v or "anyOf" in v or v.get("type") == "array") else v.get("type", "any")
        extra = ""
        if "enum" in v:
            extra = " one of " + "/".join(map(str, v["enum"]))
        elif "default" in v and v["default"] is not None:
            extra = f" default {v['default']}"
        out.append(f"`{k}` ({t}{', required' if k in req else ''}{extra})")
    return "; ".join(out)


lines = ["# OneHop API reference", "", "_Generated from the running app by `python -m scripts.generate_api_docs`. Interactive version: `/docs` (Swagger) and `/redoc`._", "",
         "Base URL: `http://localhost:8000/api`. Send `Authorization: Bearer <access_token>` where **Auth** says yes. All errors look like "
         "`{\"error\": {\"code\": \"...\", \"message\": \"...\"}}`.", "",
         "| Status | Meaning |", "|---|---|", "| 401 | missing, invalid or expired access token (call `/auth/refresh`) |", "| 403 | you are a member but your role is not allowed to do this |",
         "| 404 | not found, **or** you are not a member of that trip (existence is not revealed) |", "| 409 | conflict (duplicate email, already invited, already settled...) |",
         "| 422 | validation failed; `message` names the field |", "| 429 | rate limited / too many failed logins |", "| 502 | an external provider (maps, routing) failed; nothing was saved |", ""]
groups: dict[str, list[str]] = {}
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        tag = (op.get("tags") or ["other"])[0]
        body = ops[method].get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
        ok = next(((c, r) for c, r in op["responses"].items() if c.startswith("2")), ("200", {}))
        resp = ref_name(ok[1].get("content", {}).get("application/json", {}).get("schema")) if ok[1].get("content") else "no body"
        params = [p for p in op.get("parameters", []) if p["in"] in ("query", "path")]
        doc = (op.get("description") or op.get("summary") or "").strip().replace("\n", " ")
        rows = [f"#### `{method.upper()} /api{path}`", doc, "",
                f"- **Auth:** {'yes' if op.get('security') else 'no'}",
                f"- **Parameters:** " + (", ".join(f"`{p['name']}` ({p['in']}{', required' if p.get('required') else ''})" for p in params) or "none"),
                f"- **Request body:** " + (f"`{ref_name(body)}` → {fields(ref_name(body))}" if body else "none"),
                f"- **Success:** `{ok[0]}` → `{resp}`", ""]
        groups.setdefault(tag, []).append("\n".join(rows))
for tag in sorted(groups):
    lines += [f"## {tag}", ""] + groups[tag]
lines += ["## Live updates (WebSocket)", "", "`ws://localhost:8000/api/ws` (not part of OpenAPI). JSON messages:", "",
          "1. client sends `{\"type\":\"auth\",\"token\":\"<access token>\"}` as the **first** message (within 5 s); server answers `{\"type\":\"auth.ok\"}`. The token is never put in the URL.",
          "2. client sends `{\"type\":\"subscribe\",\"trip_id\":\"<uuid>\"}`; allowed only for **accepted** members. Answer: `{\"type\":\"subscribed\"}` or `{\"type\":\"error\",\"code\":\"forbidden\"}`. Also `unsubscribe` and `ping` (→ `pong`).",
          "3. server pushes small hints: `trip.updated`, `trip.deleted`, `itinerary.changed`, `expense.changed`, `booking.changed`, `member.changed`, `route.changed` (each with `trip_id`, `actor_id`, `at`) and, on your own channel, `notification.created` / `invitation.created`.",
          "4. close codes: `4401` bad/expired token or no auth, `4429` too many connections for this user, `1008` request from a foreign website (Origin check).",
          "Events carry no data; re-fetch with the normal REST endpoint (permissions are enforced there). Removed members stop receiving a trip's events immediately.", ""]
Path("docs").mkdir(exist_ok=True)
Path("docs/API.md").write_text("\n".join(lines), encoding="utf-8")
print(f"wrote docs/API.md: {sum(len(v) for v in groups.values())} endpoints in {len(groups)} groups")
