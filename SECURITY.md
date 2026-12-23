# Security

Use synthetic data and a dedicated database. Never include secrets, cookies, personal records or raw uploads in issues or screenshots. Report sensitive findings privately to the repository owner through the contact channel on the [portfolio](https://diegoprac.github.io/portfolio/). Include the revision, expected behavior, observed behavior and a minimal, redacted reproduction.

Passwords use Argon2. Session cookies are HttpOnly and SameSite Lax, secure when APP_ORIGIN starts with HTTPS. The database stores session digests. Write requests require an application header and reject a mismatching Origin when present. Keep the frontend same-origin. Application login limits are process-local. The server must enforce access even if the UI hides a control.

Before public use, add shared rate limiting, request limits at the proxy, TLS, restricted database roles, backups, retention rules, dependency review and monitoring. Uploads remain in PostgreSQL until deletion, including source bytes. Do not upload real personal, payment or regulated data to a demo. Treat exported values as untrusted. No independent security certification is claimed.
