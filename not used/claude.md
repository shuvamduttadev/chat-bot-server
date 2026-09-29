# Claude.md — AI Support Agent Chatbot Widget System
## Complete Implementation Reference
**Stack:** FastAPI (Backend) · Next.js (Dashboard Frontend) · React (Widget) · PostgreSQL · Redis · Pusher
**Version:** 3.0.0

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Database Schema — Full Review & Corrections](#2-database-schema--full-review--corrections)
3. [Flow 1 — Widget Mount & Registration](#3-flow-1--widget-mount--registration)
4. [Flow 2 — Widget Mount Returning Visit](#4-flow-2--widget-mount-returning-visit)
5. [Flow 3 — Widget Token Expired](#5-flow-3--widget-token-expired)
6. [Flow 4 — Cookie Deleted](#6-flow-4--cookie-deleted)
7. [Flow 5 — Email OTP Authentication (auth_mode = authenticated)](#7-flow-5--email-otp-authentication-auth_mode--authenticated)
8. [Flow 6 — Anonymous Chat (auth_mode = anonymous)](#8-flow-6--anonymous-chat-auth_mode--anonymous)
9. [Flow 7 — Returning Verified User](#9-flow-7--returning-verified-user)
10. [Flow 8 — Start New Conversation](#10-flow-8--start-new-conversation)
11. [Flow 9 — Send Message & LLM Streaming](#11-flow-9--send-message--llm-streaming)
12. [Flow 10 — Session Token Expired Mid Chat](#12-flow-10--session-token-expired-mid-chat)
13. [Flow 11 — Resume Old Conversation](#13-flow-11--resume-old-conversation)
14. [Flow 12 — File/Image Attachment Upload](#14-flow-12--fileimage-attachment-upload)
15. [Flow 13 — Message Feedback (Like/Dislike)](#15-flow-13--message-feedback-likedislike)
16. [API Endpoints Reference](#16-api-endpoints-reference)
17. [Token Design](#17-token-design)
18. [Redis Keys Reference](#18-redis-keys-reference)
19. [Security Rules](#19-security-rules)
20. [Missing Endpoints to Build](#20-missing-endpoints-to-build)

---

## 1. Project Overview

A white-label embeddable AI chatbot widget. Dashboard users (customers) create a chatbot, configure it, and embed the widget on their website via a script tag. End users (visitors) interact with the chatbot on that website.

### Key Actors

| Actor | Description |
|---|---|
| Platform Owner | The company running this system |
| Dashboard User | Customer — creates chatbots, configures them via dashboard |
| Widget Visitor | End user visiting the customer's website |
| Guest Visitor | Widget visitor chatting anonymously |
| Verified Visitor | Widget visitor who completed email OTP verification |

### Auth Modes (Per Chatbot)

| Mode | Behaviour |
|---|---|
| `anonymous` | Widget opens chat immediately, no email required |
| `authenticated` | Widget requires email + OTP verification before first message |

---

## 2. Database Schema — Full Review & Corrections

### 2.1 users ✅ Correct — No Changes Needed

```
id, email, hashed_password, full_name, is_active, is_verified,
is_superuser, created_at, updated_at, deleted_at
```

No changes needed. Schema is clean and complete.

---

### 2.2 chatbots — Changes Required

**BEFORE (current columns):**
```
id, user_id, name, api_key, status, model_name, model_provider,
config_version, created_at, updated_at, deleted_at
```

**AFTER (corrected columns):**
```
id, user_id, name, api_key, status, model_name, model_provider,
config_version, auth_mode, allowed_origins, created_at, updated_at, deleted_at
```

**Changes:**

| Action | Column | Type | Reason |
|---|---|---|---|
| ➕ ADD | `auth_mode` | `VARCHAR(20) DEFAULT 'anonymous'` | Core feature — controls whether chatbot requires email OTP or allows anonymous chat. Values: `anonymous`, `authenticated` |
| ➕ ADD | `allowed_origins` | `JSON` | CORS whitelist for this chatbot. e.g. `["https://example.com"]`. Currently stored in `chatbot_limits.allowed_domains` but logically belongs on the chatbot itself since it controls which sites can embed it |
| 🔁 MOVE | `allowed_domains` | from `chatbot_limits` | Remove from `chatbot_limits` — it belongs on `chatbots` as `allowed_origins` |

---

### 2.3 chatbot_widgets ✅ Correct — Minor Addition

**BEFORE (current columns):**
```
id, chatbot_id, ip_address, user_agent, browser, os, region,
country, is_blocked, last_seen_at, created_at
```

**AFTER (corrected columns):**
```
id, chatbot_id, ip_address, user_agent, browser, os, region,
country, is_blocked, last_seen_at, created_at
```

No structural changes. The schema is correct. One note: `ip_address` should be stored as `INET` type in PostgreSQL for proper indexing, not `VARCHAR(45)`. Update the column type in migration.

---

### 2.4 chatbot_widget_token_registry ✅ Correct — No Changes Needed

```
id, widget_id, token_jti, issued_at, expires_at, revoked, revoked_at
```

Schema is correct. `token_jti` stores only the JWT ID claim — NOT the full JWT token.

---

### 2.5 chatbot_widget_user_links — REMOVE THIS TABLE

This table was designed for the parent-site identify() flow which has been removed. It is replaced entirely by `widget_verified_emails`.

**Action: DROP this table entirely.**

---

### 2.6 NEW TABLE — widget_verified_emails

Replaces `chatbot_widget_user_links`. Tracks email-verified visitors per widget device.

```
id              UUID PK
widget_id       UUID FK → chatbot_widgets.id    (index)
chatbot_id      UUID FK → chatbots.id           (index)
email           VARCHAR(255) NOT NULL
verified_at     TIMESTAMPTZ NOT NULL
last_seen_at    TIMESTAMPTZ

UNIQUE constraint: (widget_id, chatbot_id, email)
```

---

### 2.7 NEW TABLE — widget_otp_attempts

Tracks OTP generation and verification attempts for rate limiting and security.

```
id              UUID PK
widget_id       UUID FK → chatbot_widgets.id    (index)
chatbot_id      UUID FK → chatbots.id
email           VARCHAR(255) NOT NULL
otp_hash        VARCHAR(255) NOT NULL            -- bcrypt hash of the OTP, never plaintext
attempts        INT DEFAULT 0                    -- failed verification attempts
expires_at      TIMESTAMPTZ NOT NULL             -- OTP valid for 10 minutes
used            BOOLEAN DEFAULT FALSE            -- true after successful verification
created_at      TIMESTAMPTZ

INDEX on: (widget_id, email, used, expires_at)
```

---

### 2.8 chatbot_conversations — Changes Required

**BEFORE (current columns):**
```
id, chatbot_id, widget_id, user_id, title, status, started_at,
last_message_at, is_complete, ended_at
```

**AFTER (corrected columns):**
```
id, chatbot_id, widget_id, email, title, status, started_at,
last_message_at, ended_at
```

**Changes:**

| Action | Column | Reason |
|---|---|---|
| 🔁 REPLACE `user_id` → `email` | `email VARCHAR(255) NULLABLE` | System no longer links to `users` table for widget visitors. Identity is the verified email. NULL for anonymous chat. |
| ➖ REMOVE | `is_complete` | Wrong concept on conversation level. `is_complete` belongs on `chatbot_messages` for streaming state, not on the conversation. Status column (`active`, `closed`, `archived`) already covers conversation lifecycle. |

---

### 2.9 chatbot_messages — Changes Required

**BEFORE (current columns):**
```
id (UUID), conversation_id, role, content, attachments,
feedback, feedback_at, token_count, response_time_ms,
moderation_flagged, moderation_score, created_at
```

**AFTER (corrected columns):**
```
id (BIGSERIAL), conversation_id, role, content, is_complete,
attachments, feedback, feedback_at, token_count, response_time_ms,
moderation_flagged, moderation_score, created_at
```

**Changes:**

| Action | Column | Type | Reason |
|---|---|---|---|
| 🔁 CHANGE `id` type | `UUID` → `BIGSERIAL` | Messages must be ordered by insertion order for correct conversation display. UUID has no natural order. `ORDER BY id ASC` on BIGSERIAL is a clustered index scan — fastest possible. |
| ➕ ADD | `is_complete` | `BOOLEAN DEFAULT FALSE` | Critical for streaming. Set to `false` when assistant message row is inserted, `true` when streaming ends. Without this you cannot distinguish in-progress vs complete messages. |

---

### 2.10 chatbot_limits — Changes Required

**BEFORE (current columns):**
```
id, chatbot_id, monthly_message_limit, max_tokens_per_message,
rate_limit_per_minute, allowed_domains
```

**AFTER (corrected columns):**
```
id, chatbot_id, monthly_message_limit, max_tokens_per_message,
rate_limit_per_minute
```

**Changes:**

| Action | Column | Reason |
|---|---|---|
| ➖ REMOVE | `allowed_domains` | Moved to `chatbots.allowed_origins`. Domain restriction is a chatbot-level config, not a limits config. |

---

### 2.11 chatbot_ui_settings ✅ Correct — No Changes Needed

Schema is complete and well structured. All feature flags are present. No changes needed.

---

### 2.12 chatbot_behavior_settings ✅ Correct — No Changes Needed

Schema is complete. No changes needed.

---

### 2.13 chatbot_analytics_settings ✅ Correct — No Changes Needed

Schema is complete. No changes needed.

---

### Complete Schema Change Summary

| Table | Action | Details |
|---|---|---|
| `chatbots` | MODIFY | Add `auth_mode`, add `allowed_origins`, these are core chatbot-level settings |
| `chatbot_widgets` | NO CHANGE | Correct as-is |
| `chatbot_widget_token_registry` | NO CHANGE | Correct as-is |
| `chatbot_widget_user_links` | DROP | Entire table removed — replaced by email OTP flow |
| `widget_verified_emails` | CREATE NEW | Tracks email-verified device-to-email links |
| `widget_otp_attempts` | CREATE NEW | OTP generation and attempt tracking |
| `chatbot_conversations` | MODIFY | Replace `user_id` with `email`, remove `is_complete` |
| `chatbot_messages` | MODIFY | Change `id` to BIGSERIAL, add `is_complete` |
| `chatbot_limits` | MODIFY | Remove `allowed_domains` (moved to chatbots) |
| `chatbot_ui_settings` | NO CHANGE | Correct as-is |
| `chatbot_behavior_settings` | NO CHANGE | Correct as-is |
| `chatbot_analytics_settings` | NO CHANGE | Correct as-is |

---

## 3. Flow 1 — Widget Mount & Registration

**Trigger:** Widget JS loads on host website for the first time. No `widget_token` cookie exists.

**Endpoints used:**
- `GET /v1/chatbot/widgets/{chatbot_id}/config`
- `POST /v1/chatbot/widgets/register`

```
Widget JS executes on host website
        ↓
Read chatbot_id from window.ChatWidgetConfig.chatbot_id
        ↓
GET /v1/chatbot/widgets/{chatbot_id}/config
  No auth required
  Returns: { appId, title, subtitle, logo, greeting, colors, widget, features }
  Widget uses this to render UI — colors, branding, position, feature flags
        ↓
Check cookie → widget_token NOT found
        ↓
POST /v1/chatbot/widgets/register
  Body: { chatbot_id }
  Headers: Origin (sent automatically by browser)
        ↓
Backend Steps:
  1. Validate Origin against chatbots.allowed_origins
     → Not allowed: return 403. Widget renders silently inactive.
  2. Confirm chatbot exists and status = 'active'
     → Inactive chatbot: return 403
  3. Generate widget_id (UUID)
  4. Collect device metadata from request:
       ip_address  ← from request headers (X-Forwarded-For)
       user_agent  ← from request headers
       browser     ← parsed from user_agent
       os          ← parsed from user_agent
       region      ← IP geolocation lookup
       country     ← IP geolocation lookup
  5. INSERT into chatbot_widgets (id, chatbot_id, ip, user_agent, browser, os, region, country)
  6. Generate widget_token JWT (30 days expiry, include jti)
  7. INSERT into chatbot_widget_token_registry (widget_id, token_jti, issued_at, expires_at)
  8. Set HttpOnly cookie: __Host-widget_token=<jwt>; Secure; HttpOnly; SameSite=None; Path=/
  9. Return: { widget_id, chatbot_id, widget_token, expires_at }
        ↓
Widget renders chat bubble icon in bottom corner
Widget checks chatbot.auth_mode from config response:
  auth_mode = 'authenticated' → show email gate on chat open
  auth_mode = 'anonymous'     → open chat directly
```

---

## 4. Flow 2 — Widget Mount Returning Visit

**Trigger:** Widget JS loads, `widget_token` cookie exists.

**Endpoints used:**
- `GET /v1/chatbot/widgets/{chatbot_id}/config`
- `GET /v1/chatbot/widgets/{chatbot_id}/verify`

```
Widget JS executes
        ↓
Read chatbot_id from window.ChatWidgetConfig
        ↓
GET /v1/chatbot/widgets/{chatbot_id}/config
  Returns UI config for rendering
        ↓
Check cookie → widget_token FOUND
        ↓
GET /v1/chatbot/widgets/{chatbot_id}/verify
  Headers: cookie sent automatically by browser
        ↓
Backend Steps:
  1. Read widget_token from cookie
  2. Verify JWT signature (hardcoded algorithm — never trust token header alg)
  3. Check token not expired
  4. Check jti not in Redis revocation set
  5. Validate chatbot_id in token matches chatbot_id in URL path
     → Mismatch: return 403
  6. Check chatbot_widgets.is_blocked = false
     → Blocked: return 403
  7. UPDATE chatbot_widgets SET last_seen_at = NOW()
  8. Silently reissue new widget_token (same widget_id, fresh 30 day expiry, new jti)
  9. Revoke old jti in Redis (key: revoked_jti:{old_jti}, TTL: remaining old token lifetime)
  10. INSERT new jti into chatbot_widget_token_registry
  11. Check widget_verified_emails WHERE widget_id = ? AND chatbot_id = ? ORDER BY last_seen_at DESC
  12. Return: {
        is_valid: true,
        widget_id: "...",
        requires_auth: chatbot.auth_mode == 'authenticated',
        already_verified: bool,
        masked_email: "j***@example.com" if already_verified else null
      }
        ↓
Widget renders chat bubble
If requires_auth = false → anonymous mode, open chat directly
If requires_auth = true AND already_verified = true → show "Continue as j***@example.com"
If requires_auth = true AND already_verified = false → show email input on chat open
```

**Note:** Current `WidgetVerifyResponse` only returns `{ widget_id, is_valid }`. This needs to be extended to include `requires_auth`, `already_verified`, and `masked_email`.

---

## 5. Flow 3 — Widget Token Expired

**Trigger:** `widget_token` cookie exists but JWT `exp` has passed.

**Endpoints used:**
- `GET /v1/chatbot/widgets/{chatbot_id}/verify` → returns 401
- NEW: `POST /v1/chatbot/widgets/refresh` (needs to be built)

```
GET /v1/chatbot/widgets/{chatbot_id}/verify
  → Backend returns 401 with error code: TOKEN_EXPIRED
        ↓
Widget sends expired token to refresh endpoint:
POST /v1/chatbot/widgets/refresh
  Body: { expired_token, chatbot_id }
        ↓
Backend Steps:
  1. Decode JWT WITHOUT expiry validation
  2. Verify JWT SIGNATURE — must be valid even if expired
     → Invalid signature: reject entirely, treat as new visitor (Flow 1)
  3. Extract widget_id from payload
  4. Confirm widget_id exists in chatbot_widgets and is_blocked = false
  5. Generate fresh widget_token (same widget_id, new 30 day expiry, new jti)
  6. INSERT new jti into chatbot_widget_token_registry
  7. Set new cookie
  8. Return: { widget_id, widget_token, expires_at }
        ↓
Widget continues normally
If auth_mode = 'authenticated': check widget_verified_emails for existing verification
Guest history preserved — widget_id is unchanged
```

**Critical Rule:** The expired token is always decoded on the BACKEND only. The frontend never decodes JWTs to extract widget_id. This prevents fake expired token attacks.

---

## 6. Flow 4 — Cookie Deleted

**Trigger:** User manually cleared cookies or cookie expired without a refresh opportunity.

```
Widget JS executes
        ↓
GET /v1/chatbot/widgets/{chatbot_id}/verify
  No cookie sent → backend returns 401 with error code: NO_TOKEN
        ↓
Widget treats this as first visit → Flow 1
POST /v1/chatbot/widgets/register → new widget_id created
        ↓
If auth_mode = 'anonymous':
  No history recoverable
  Widget starts fresh as new anonymous visitor

If auth_mode = 'authenticated':
  Widget shows email input
  User re-enters email → OTP flow runs again (Flow 5)
  After verification: widget_verified_emails links new widget_id to email
  Conversation history restored — fetched by email + chatbot_id
```

---

## 7. Flow 5 — Email OTP Authentication (auth_mode = authenticated)

**Trigger:** User opens chat widget on a chatbot with `auth_mode = 'authenticated'` and is not yet verified.

**Endpoints used:**
- NEW: `POST /v1/chatbot/widgets/auth/request-otp`
- NEW: `POST /v1/chatbot/widgets/auth/verify-otp`

```
User clicks chat bubble
        ↓
Widget shows email input screen:
  "Enter your email to start chatting"
        ↓
User enters email → clicks Continue
        ↓
POST /v1/chatbot/widgets/auth/request-otp
  Headers: cookie (widget_token)
  Body: { email, chatbot_id }
        ↓
Backend Steps:
  1. Verify widget_token from cookie
  2. Validate email format
  3. Check rate limit: max 3 OTP requests per email per hour
     → Redis key: rate:otp:{chatbot_id}:{email}
     → Exceeded: return 429 "Too many OTP requests"
  4. Generate 6 digit OTP (cryptographically random)
  5. Hash OTP using bcrypt (never store plaintext)
  6. INSERT into widget_otp_attempts:
       (widget_id, chatbot_id, email, otp_hash, expires_at=now+10min, attempts=0)
  7. Send OTP email to user
  8. Return: { success: true, masked_email: "j***@example.com" }
        ↓
Widget shows OTP input screen:
  "Enter the 6-digit code sent to j***@example.com"
  [Resend code] link (after 60 seconds)
        ↓
User enters OTP → clicks Verify
        ↓
POST /v1/chatbot/widgets/auth/verify-otp
  Headers: cookie (widget_token)
  Body: { email, otp, chatbot_id }
        ↓
Backend Steps:
  1. Verify widget_token from cookie
  2. Fetch latest OTP record from widget_otp_attempts:
       WHERE widget_id = ? AND email = ? AND used = false AND expires_at > NOW()
     → Not found: return 401 "OTP expired or not requested"
  3. Check attempts < 5
     → Exceeded: mark OTP as used, return 429 "Too many failed attempts"
  4. Compare submitted OTP against otp_hash using bcrypt verify
     → Mismatch:
         UPDATE widget_otp_attempts SET attempts = attempts + 1
         Return 401 "Invalid OTP"
     → Match:
  5. UPDATE widget_otp_attempts SET used = true
  6. UPSERT into widget_verified_emails:
       (widget_id, chatbot_id, email, verified_at, last_seen_at=now)
       ON CONFLICT (widget_id, chatbot_id, email) → UPDATE last_seen_at = NOW()
  7. Generate session_token JWT (1 hour):
       { session_id: null, widget_id, chatbot_id, email, role: 'authenticated' }
       Note: session_id is null at this stage — set when conversation starts
  8. Return: { success: true, session_token }
        ↓
Client stores session_token in JS memory (module-scoped variable, NOT sessionStorage)
Widget shows conversation list (fetch past conversations by email)
User can now start or resume a conversation
```

---

## 8. Flow 6 — Anonymous Chat (auth_mode = anonymous)

**Trigger:** User opens chat on a chatbot with `auth_mode = 'anonymous'`.

**Endpoints used:**
- `POST /v1/chatbot/widgets/conversation/start`

```
User clicks chat bubble
        ↓
Widget checks auth_mode from config → 'anonymous'
        ↓
No email input shown
        ↓
POST /v1/chatbot/widgets/conversation/start
  Headers: cookie (widget_token)
  Body: { chatbot_id }
        ↓
Backend Steps:
  1. Verify widget_token from cookie
  2. Confirm chatbot.auth_mode = 'anonymous'
  3. Check rate limit: max 5 new conversations per hour per widget_id
  4. Generate conversation_id (UUID)
  5. INSERT into chatbot_conversations:
       (id, chatbot_id, widget_id, email=null, status='active', started_at)
  6. Generate session_token JWT (1 hour):
       { session_id: conversation_id, widget_id, chatbot_id, email: null, role: 'anonymous' }
  7. Return: { conversation_id, session_token }
        ↓
Client stores session_token in JS memory
Widget subscribes to Pusher private channel: private-session-{conversation_id}
Chat window opens immediately — user can type
```

---

## 9. Flow 7 — Returning Verified User

**Trigger:** User returns to site. `widget_token` cookie exists. `auth_mode = 'authenticated'`. User was previously verified on this device.

**Endpoints used:**
- `GET /v1/chatbot/widgets/{chatbot_id}/verify`
- `GET /v1/chatbot/widgets/conversations`

```
Widget mounts → verify flow runs (Flow 2)
        ↓
Verify response returns:
  { is_valid: true, requires_auth: true, already_verified: true, masked_email: "j***@example.com" }
        ↓
Widget shows:
  "Continue as j***@example.com"     [Continue]
  "Use a different email"
        ↓
User clicks Continue:
        ↓
No OTP required — device already verified
        ↓
Generate session_token for this device (widget_id + email from widget_verified_emails)
UPDATE widget_verified_emails SET last_seen_at = NOW()
        ↓
GET /v1/chatbot/widgets/conversations?chatbot_id={id}
  Headers: cookie (widget_token)
  Backend fetches: SELECT * FROM chatbot_conversations
                   WHERE email = ? AND chatbot_id = ?
                   ORDER BY last_message_at DESC
  Returns conversation list
        ↓
Widget shows past conversations list
User can click any to resume or start new

User clicks "Use a different email":
        ↓
Show email input → full OTP flow runs again (Flow 5)
New email linked to this widget_id
```

---

## 10. Flow 8 — Start New Conversation

**Trigger:** User clicks "New Chat" button inside the widget. Already has a valid session_token in memory.

**Endpoints used:**
- `POST /v1/chatbot/widgets/conversation/start`

```
User clicks New Chat
        ↓
POST /v1/chatbot/widgets/conversation/start
  Headers: cookie (widget_token)
  Body: { chatbot_id }
        ↓
Backend Steps:
  1. Verify widget_token (signature, expiry, jti revocation)
  2. Extract widget_id, chatbot_id
  3. Check chatbot_widgets.is_blocked = false
  4. Check rate limit: max 5 new conversations per hour per widget_id
     → Redis key: rate:conversation:{widget_id}
     → Exceeded: return 429
  5. Resolve email:
     If auth_mode = 'authenticated':
       Fetch email from widget_verified_emails WHERE widget_id = ? AND chatbot_id = ?
     If auth_mode = 'anonymous':
       email = null
  6. Generate conversation_id (UUID)
  7. INSERT into chatbot_conversations:
       (id, chatbot_id, widget_id, email, status='active', started_at=NOW())
  8. Generate session_token JWT (1 hour):
       { session_id: conversation_id, widget_id, chatbot_id, email, role }
  9. Return: { conversation_id, session_token }
        ↓
Client updates session_token in JS memory
Widget subscribes to Pusher private channel: private-session-{conversation_id}
        ↓
Pusher auth flow:
  Widget calls POST /v1/pusher/auth
    Headers: Authorization: Bearer <session_token>
    Body: { socket_id, channel_name }
  Backend verifies session_token
  Confirms channel_name = private-session-{conversation_id from token}
  Returns Pusher auth string
        ↓
Chat window ready for input
```

---

## 11. Flow 9 — Send Message & LLM Streaming

**Trigger:** User types a message and sends it.

**Endpoints used:**
- `POST /v1/chatbot/widgets/message/send`
- `POST /v1/pusher/auth` (already established on conversation start)

```
User types message and hits Send
        ↓
POST /v1/chatbot/widgets/message/send
  Headers: Authorization: Bearer <session_token from JS memory>
  Body: { chatbot_id, conversation_id, message }
        ↓
Backend — Validation:
  1. Verify session_token (signature + expiry)
  2. Extract conversation_id, widget_id, email from token
  3. Confirm body.conversation_id matches token conversation_id
  4. Confirm conversation exists in DB and status = 'active'
  5. Confirm conversation.widget_id matches token widget_id
  6. Check rate limit: max 20 messages per minute per widget_id
     → Redis key: rate:msg:{widget_id}
     → Exceeded: return 429
  7. Check chatbot_limits.monthly_message_limit if set
     → Exceeded: return 429 with message "Monthly limit reached"
  8. Validate message length: max 4000 characters
     → Exceeded: return 400
        ↓
Backend — Save User Message:
  9.  INSERT into chatbot_messages:
        (conversation_id, role='user', content, is_complete=true, created_at)
      Returns: message_id (BIGSERIAL)
  10. UPDATE chatbot_conversations SET last_message_at = NOW()
  11. Generate new session_token (1 hour, sliding reset)
  12. Return immediately HTTP 200:
        Body: { message_id, status: "processing" }
        Header: x-session-token: <new_jwt>
        ↓
Client immediately:
  Update JS memory session_token from x-session-token header
  Show typing indicator in UI
        ↓
Backend — Async LLM Processing (background task):
  13. Fetch last N messages from chatbot_conversations WHERE conversation_id = ?
      SELECT role, content FROM chatbot_messages
      WHERE conversation_id = ? AND is_complete = true
      ORDER BY id ASC
      LIMIT 20
  14. Build LLM messages array: [{ role, content }, ...]
  15. Prepend system prompt from chatbot_behavior_settings.system_role
  16. INSERT empty assistant message:
        (conversation_id, role='assistant', content='', is_complete=false)
      Returns: assistant_message_id
  17. Call LLM API with streaming enabled (model from chatbot.model_name)
        ↓
For each streaming chunk from LLM:
  18. Pusher.trigger(
        channel: private-session-{conversation_id},
        event: message.chunk,
        data: { message_id: assistant_message_id, chunk: "text...", is_final: false }
      )
        ↓
On final chunk:
  19. UPDATE chatbot_messages SET
        content = full_assembled_text,
        is_complete = true,
        token_count = N,
        response_time_ms = elapsed
      WHERE id = assistant_message_id
  20. UPDATE chatbot_conversations SET last_message_at = NOW()
  21. If conversation.title IS NULL and this is first exchange:
        Set title = first 60 chars of user message
        UPDATE chatbot_conversations SET title = ?
  22. Pusher.trigger(
        event: message.chunk,
        data: { message_id: assistant_message_id, chunk: "", is_final: true }
      )
        ↓
Client Pusher listener:
  Each chunk → append text to message bubble in UI
  is_final: true → stop typing indicator, message complete
```

---

## 12. Flow 10 — Session Token Expired Mid Chat

**Trigger:** Session token in JS memory has expired (1 hour idle). User tries to send a message.

**Endpoints used:**
- `POST /v1/chatbot/widgets/message/send` → returns 401
- NEW: `POST /v1/chatbot/widgets/conversation/resume/{conversation_id}`

```
User sends message after 1+ hour idle
        ↓
POST /v1/chatbot/widgets/message/send → 401 TOKEN_EXPIRED
        ↓
Widget shows prompt:
  "Your session expired. Continue?"
  [Continue]    [Start New Chat]
        ↓
User clicks Continue:
        ↓
POST /v1/chatbot/widgets/conversation/resume/{conversation_id}
  Headers: cookie (widget_token — still valid)
        ↓
Backend Steps:
  1. Verify widget_token from cookie
  2. Fetch conversation from chatbot_conversations
  3. Confirm conversation.widget_id matches this widget_id
  4. Confirm conversation.status != 'archived'
  5. Generate fresh session_token (new 1 hour window, same conversation_id)
  6. Return: { session_token }
        ↓
Client: update JS memory session_token
Retry the original message
Conversation continues on same conversation_id — full history preserved
```

---

## 13. Flow 11 — Resume Old Conversation

**Trigger:** User opens widget and clicks on a past conversation from the list.

**Endpoints used:**
- `GET /v1/chatbot/widgets/conversations?chatbot_id={id}`
- NEW: `POST /v1/chatbot/widgets/conversation/resume/{conversation_id}`
- NEW: `GET /v1/chatbot/widgets/conversation/{conversation_id}/messages`

```
User opens widget
        ↓
GET /v1/chatbot/widgets/conversations?chatbot_id={id}
  Headers: cookie (widget_token)
        ↓
Backend:
  1. Verify widget_token, extract widget_id
  2. Resolve identity:
     If auth_mode = 'authenticated':
       Fetch email from widget_verified_emails WHERE widget_id = ? AND chatbot_id = ?
       SELECT * FROM chatbot_conversations WHERE email = ? AND chatbot_id = ?
       ORDER BY last_message_at DESC NULLS LAST, started_at DESC
     If auth_mode = 'anonymous':
       SELECT * FROM chatbot_conversations WHERE widget_id = ? AND chatbot_id = ?
       ORDER BY last_message_at DESC NULLS LAST, started_at DESC
  3. Return: { conversations: [{ id, chatbot_id, title, status, started_at, last_message_at, ended_at }] }
        ↓
Widget shows conversation list
        ↓
User clicks a past conversation
        ↓
POST /v1/chatbot/widgets/conversation/resume/{conversation_id}
  Headers: cookie (widget_token)
        ↓
Backend:
  1. Verify widget_token
  2. Fetch conversation
  3. Confirm ownership:
       conversation.widget_id = this widget_id
       OR (auth_mode = 'authenticated' AND conversation.email = verified email for this widget)
     → Neither match: return 403
  4. If conversation.status = 'closed' → UPDATE SET status = 'active'
  5. Generate fresh session_token (1 hour, this conversation_id)
  6. Return: { session_token }
        ↓
Client: JS memory session_token updated
Subscribe to Pusher: private-session-{conversation_id}
        ↓
GET /v1/chatbot/widgets/conversation/{conversation_id}/messages
  Headers: Authorization: Bearer <session_token>
  Returns: paginated messages ordered by id ASC
        ↓
Chat window shows full history
User continues chatting on same thread
```

---

## 14. Flow 12 — File/Image Attachment Upload

**Trigger:** User clicks the attachment button and selects a file (image or PDF). Only available if `chatbot_ui_settings.allow_file_upload = true`.

**Endpoints used:**
- NEW: `POST /v1/chatbot/widgets/upload`
- `POST /v1/chatbot/widgets/message/send`

```
User clicks attachment icon
Widget checks allow_file_upload from config → true
        ↓
File picker opens
User selects file (image: jpg/png/webp, document: pdf)
        ↓
Client validates before upload:
  - File size: max 10MB
  - File type: image/jpeg, image/png, image/webp, application/pdf
  → Invalid: show error, do not upload
        ↓
POST /v1/chatbot/widgets/upload
  Headers:
    Authorization: Bearer <session_token>
    Content-Type: multipart/form-data
  Body:
    file: <binary>
    conversation_id: <uuid>
    chatbot_id: <uuid>
        ↓
Backend Steps:
  1. Verify session_token
  2. Validate file type (whitelist only)
  3. Validate file size (max 10MB)
  4. Scan file (ClamAV or cloud AV API) — reject if malicious
  5. Generate unique filename: {uuid}.{ext}
  6. Upload to cloud storage (S3/Cloudinary/GCS)
  7. Return: {
       url: "https://cdn.yourapp.com/uploads/{uuid}.{ext}",
       type: "image" | "pdf",
       name: "original_filename.pdf",
       size_bytes: 204800
     }
        ↓
Client holds attachment metadata in state
User can add a text message or send attachment alone
        ↓
POST /v1/chatbot/widgets/message/send
  Body: {
    chatbot_id,
    conversation_id,
    message: "Here is my invoice" (optional — can be null),
    attachments: [{ url, type, name, size_bytes }]
  }
        ↓
Backend saves message with attachments JSONB field populated
LLM receives file content:
  - Images: passed as image_url in LLM API call (vision models)
  - PDFs: extract text first, pass as text content
```

---

## 15. Flow 13 — Message Feedback (Like/Dislike)

**Trigger:** User clicks thumbs up or thumbs down on an assistant message. Only available if `chatbot_ui_settings.show_feedback_button = true`.

**Endpoints used:**
- NEW: `PATCH /v1/chatbot/widgets/message/{message_id}/feedback`

```
User clicks thumbs up or thumbs down on assistant message
        ↓
PATCH /v1/chatbot/widgets/message/{message_id}/feedback
  Headers: Authorization: Bearer <session_token>
  Body: { feedback: "liked" | "disliked" }
        ↓
Backend Steps:
  1. Verify session_token
  2. Fetch message by message_id
  3. Confirm message.conversation_id is in session_token.conversation_id
  4. Confirm message.role = 'assistant'
     → User message: return 400 "Feedback only allowed on assistant messages"
  5. UPDATE chatbot_messages SET
       feedback = body.feedback,
       feedback_at = NOW()
     WHERE id = message_id
  6. Return: { success: true }
        ↓
Widget updates UI:
  Thumbs up/down icon shows as selected/active
  If user clicks same button again → toggle off (set feedback = null)
  If user clicks opposite → switch feedback
```

---

## 16. API Endpoints Reference

### Existing Endpoints (from OpenAPI spec)

| Method | Path | Auth | Status | Notes |
|---|---|---|---|---|
| POST | `/v1/auth/register` | None | ✅ Exists | Dashboard user registration |
| POST | `/v1/auth/login` | None | ✅ Exists | Dashboard user login |
| GET | `/v1/auth/me` | Bearer | ✅ Exists | Get current dashboard user |
| POST | `/v1/auth/token` | None | ✅ Exists | OAuth2 token |
| GET | `/v1/chatbot/appearance/{chatbot_id}` | Bearer | ✅ Exists | Get UI settings |
| PUT | `/v1/chatbot/appearance/{chatbot_id}` | Bearer | ✅ Exists | Update UI settings |
| GET | `/v1/chatbots` | Bearer | ✅ Exists | List chatbots |
| POST | `/v1/chatbots` | Bearer | ✅ Exists | Create chatbot |
| GET | `/v1/chatbots/{chatbot_id}` | Bearer | ✅ Exists | Get chatbot |
| PUT | `/v1/chatbots/{chatbot_id}` | Bearer | ✅ Exists | Update chatbot |
| DELETE | `/v1/chatbots/{chatbot_id}` | Bearer | ✅ Exists | Delete chatbot |
| POST | `/v1/chatbot/widgets/register` | None | ✅ Exists | Register widget on first mount |
| GET | `/v1/chatbot/widgets/{chatbot_id}/verify` | Cookie | ✅ Exists | Verify widget token |
| GET | `/v1/chatbot/widgets/{chatbot_id}/config` | None | ✅ Exists | Get chatbot config for widget rendering |
| POST | `/v1/chatbot/widgets/conversation/start` | Cookie | ✅ Exists | Start new conversation |
| GET | `/v1/chatbot/widgets/conversations` | Cookie | ✅ Exists | List conversations |
| POST | `/v1/chatbot/widgets/message/send` | Session token | ✅ Exists | Send message |
| POST | `/v1/pusher/auth` | Session token | ✅ Exists | Pusher private channel auth |

### Missing Endpoints — Must Be Built

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/v1/chatbot/widgets/refresh` | Expired widget token in body | Reissue widget token using same widget_id after expiry |
| POST | `/v1/chatbot/widgets/auth/request-otp` | Cookie | Generate and email OTP for email verification |
| POST | `/v1/chatbot/widgets/auth/verify-otp` | Cookie | Verify OTP, issue session token, link email to widget |
| POST | `/v1/chatbot/widgets/conversation/resume/{conversation_id}` | Cookie | Resume old conversation, get fresh session token |
| GET | `/v1/chatbot/widgets/conversation/{conversation_id}/messages` | Session token | Fetch paginated message history |
| POST | `/v1/chatbot/widgets/upload` | Session token | Upload file/image attachment to cloud storage |
| PATCH | `/v1/chatbot/widgets/message/{message_id}/feedback` | Session token | Submit like/dislike feedback on assistant message |

### Verify Endpoint Response — Needs Extension

Current `WidgetVerifyResponse`:
```json
{ "widget_id": "uuid", "is_valid": true }
```

Required `WidgetVerifyResponse`:
```json
{
  "widget_id": "uuid",
  "is_valid": true,
  "requires_auth": true,
  "already_verified": true,
  "masked_email": "j***@example.com"
}
```

### Message Send — Request Needs Extension

Current `MessageSendRequest`:
```json
{ "chatbot_id": "uuid", "conversation_id": "uuid", "message": "string" }
```

Required `MessageSendRequest`:
```json
{
  "chatbot_id": "uuid",
  "conversation_id": "uuid",
  "message": "string (optional)",
  "attachments": [{ "url": "string", "type": "image|pdf", "name": "string", "size_bytes": 0 }]
}
```

---

## 17. Token Design

### Widget Token (Cookie)

**Storage:** `__Host-widget_token` — HttpOnly, Secure, SameSite=None, Path=/
**Expiry:** 30 days, sliding (reissued on every mount)

```
Payload:
  jti         → unique token ID (stored in widget_token_registry)
  widget_id   → the device identity
  chatbot_id  → which chatbot
  token_type  → "widget"
  iat, exp
```

**Never stored in this token:** email, user_id. Identity resolved server-side from `widget_verified_emails`.

---

### Session Token (JS Memory)

**Storage:** Module-scoped JS variable inside widget bundle. Never sessionStorage, never localStorage, never a cookie.
**Expiry:** 1 hour sliding — reissued with every message response via `x-session-token` header.

```
Payload:
  jti             → unique token ID
  session_id      → active conversation_id (null before first conversation started)
  widget_id       → the device
  chatbot_id      → which chatbot
  email           → verified email (null for anonymous)
  role            → "anonymous" | "authenticated"
  token_type      → "session"
  iat, exp
```

**Sent as:** `Authorization: Bearer <token>` header on every message request.

**Tab behaviour:** Each tab has its own JS memory. Refreshing the page clears the token. Widget auto-resumes using widget_token cookie — calls resume endpoint silently.

---

## 18. Redis Keys Reference

| Key Pattern | Value | TTL | Purpose |
|---|---|---|---|
| `revoked_jti:{jti}` | "1" | Remaining token lifetime | Widget token revocation |
| `rate:msg:{widget_id}` | count | 60s | Message rate limit per widget |
| `rate:conversation:{widget_id}` | count | 3600s | New conversation rate limit |
| `rate:register:{ip}` | count | 3600s | Widget registration rate limit per IP |
| `rate:otp:{chatbot_id}:{email}` | count | 3600s | OTP request rate limit per email |

---

## 19. Security Rules

### Cookie Naming
Use `__Host-` prefix on widget cookie. This enforces: Secure must be set, Path must be /, Domain must not be set. Prevents subdomain cookie injection attacks.

### JWT Algorithm
Always hardcode the accepted algorithm server-side. Never read `alg` from the incoming token header. Always specify explicitly:
```python
jwt.decode(token, secret, algorithms=["HS256"])
```

### Session Token in JS Memory Only
Session token must live in a module-scoped JS variable. Never sessionStorage (XSS-readable). Never localStorage. Never a cookie. If page refreshes, token is gone — widget auto-resumes silently via widget_token cookie.

### OTP Security
- OTP stored as bcrypt hash only — never plaintext
- 6 digit code, cryptographically random (not `random.randint`)
- 10 minute expiry
- Max 5 failed attempts before OTP is invalidated
- Max 3 OTP requests per email per hour (Redis rate limit)
- Constant-time comparison to prevent timing attacks

### Origin Validation
Every request to widget API endpoints validates the `Origin` header against `chatbots.allowed_origins`. Requests from unlisted origins receive 403. Never allow `null` origin. Never allow wildcard `*`.

### Pusher Channels
All channels are private (prefix `private-`). The Pusher auth endpoint verifies the session_token AND confirms the requested channel name exactly matches `private-session-{conversation_id from token}`. Never use public channels.

### Rate Limiting
Applied per `widget_id` for conversation and message actions, AND per IP for registration. This prevents a single attacker from registering many widgets to bypass per-widget limits.

### File Upload Security
- Whitelist allowed MIME types: `image/jpeg`, `image/png`, `image/webp`, `application/pdf`
- Maximum 10MB per file
- Virus scan before storage
- Store in CDN/cloud storage — never serve from application server
- Filename always regenerated (UUID) — never use the original filename

---

## 20. Missing Endpoints to Build

Priority order for implementation:

| Priority | Endpoint | Needed For |
|---|---|---|
| P0 | `POST /v1/chatbot/widgets/auth/request-otp` | Core auth flow |
| P0 | `POST /v1/chatbot/widgets/auth/verify-otp` | Core auth flow |
| P0 | `POST /v1/chatbot/widgets/conversation/resume/{id}` | Session expiry recovery + old conversation resume |
| P0 | `GET /v1/chatbot/widgets/conversation/{id}/messages` | Loading conversation history |
| P1 | `POST /v1/chatbot/widgets/refresh` | Widget token expiry recovery |
| P1 | `PATCH /v1/chatbot/widgets/message/{id}/feedback` | Feedback feature |
| P2 | `POST /v1/chatbot/widgets/upload` | File attachment feature |