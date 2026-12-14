# Security Audit – Recipe API

Date: <2026-12-14>  
Author: <Melissa Corn>

## Scope

This audit covered the currently deployed/local version of the Recipe API, focusing on:

- Password storage
- Authentication (token handling)
- Authorization (ownership and roles)
- Middleware coverage
- Regression tests for known past exploits
- Evidence of correct **response codes** and **database state**

Main endpoints exercised:

- `PATCH /recipes/:id` (ownership and auth behavior)
- Supporting routes for login and data inspection (users/recipes)

---

## 1. Password Storage

**Goal:** Confirm user passwords are not stored in plaintext.

**Evidence:**

- Database: SQLite file `<path-to-db, e.g. instance/app.db>`
- Table: `users`
- Relevant column: `password_hash`
- Sample query:

  ```sql
  PRAGMA table_info(users);
  SELECT id, email, password_hash FROM users LIMIT 5;
  ```

**Result:**

- The `users` table does **not** contain a `password` column.
- The `password_hash` column contains **long, random-looking strings**, not readable passwords.
- No plaintext passwords were observed.

✅ **Conclusion:** Passwords are stored as hashes, not plaintext.

---

## 2. Authentication Behavior

**Goal:** Verify protected routes require a valid JWT and correctly reject missing/invalid tokens.

**Test route:** `PATCH /recipes/8` (known existing recipe)

### 2.1 No Token

Request:

```bash
curl -i -X PATCH http://localhost:5000/recipes/8 \
  -H "Content-Type: application/json" \
  -d '{"title": "Hacked Title Without Token"}'