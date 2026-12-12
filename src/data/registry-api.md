# Centaur registry API reference

## Public API Reference

Base URL: `https://centaur.tools/api`. All reads are public; mutations require GitHub OAuth (session cookie).

### Tools

- `GET /api/tools/` — list tools (params: `tag`, `page`, `per_page<=100`)
- `GET /api/tools/{slug}` — tool detail with provenance, forks, adjacent tools
- `POST /api/tools/` — submit a tool (auth required; MIT license required)
- `PATCH /api/tools/{slug}` — update (owner only)
- `DELETE /api/tools/{slug}` — deactivate (owner only)
- `POST /api/tools/{slug}/vote` — usefulness vote (auth)
- `DELETE /api/tools/{slug}/vote` — remove vote (auth)

### Search

- `GET /api/search/?q=...` — semantic + lexical search over the registry

### Users

- `GET /api/users/{username}` — public profile
- `PATCH /api/users/me` — update own profile (auth)
- `GET /api/users/me/data` — export own data (auth)
- `GET /api/users/me/starred` — starred tools (auth)
- `DELETE /api/users/me` — delete account (auth)

### Forum

- `GET /api/forum/categories` — list categories
- `GET /api/forum/categories/{slug}` — category with threads
- `GET /api/forum/threads/{thread_id}` — thread + replies
- `POST /api/forum/threads` — create thread (auth)
- `POST /api/forum/threads/{thread_id}/replies` — reply (auth)
- `PATCH /api/forum/replies/{reply_id}` — edit reply (auth, author only)
- `DELETE /api/forum/replies/{reply_id}` — delete reply (auth)
- `POST /api/forum/threads/{thread_id}/vote` — upvote thread (auth)

### Prior Art

- `GET /api/prior-art/` — confirmed records
- `GET /api/prior-art/pending` — open nominations
- `POST /api/prior-art/nominate` — nominate (auth)
- `POST /api/prior-art/{nomination_id}/vote` — council vote (auth, council only)

### Feed & Notifications

- `GET /api/feed/atom.xml` — public activity (Atom)
- `GET /api/notifications/` — user's notifications (auth)
- `GET /api/notifications/unread-count` — (auth)
- `POST /api/notifications/{notification_id}/read` — mark read (auth)
- `POST /api/notifications/read-all` — mark all read (auth)

### Auth

- `GET /api/auth/login` — start GitHub OAuth
- `GET /api/auth/callback` — OAuth callback
- `POST /api/auth/logout` — clear session
- `GET /api/auth/me` — current user

### Meta

- `GET /api/health` — liveness

Full machine-readable catalog: [/.well-known/api-catalog](https://centaur.tools/.well-known/api-catalog)
Full capabilities manifest: [/.well-known/capabilities.yaml](https://centaur.tools/.well-known/capabilities.yaml)

## Licensing and Attribution Policy

All registered tools must be MIT-licensed. Forks must cite parents. Prior Art nominations, once confirmed by the rotating council, are permanent and public. The moderation log is append-only.

## Links

- Website: https://centaur.tools
- Maintainer: Wander (https://github.com/wandercom)
- Part of: Exemplar stack (https://exemplar.tools)
- Contact: https://github.com/wandercom/centaur-tools/issues
