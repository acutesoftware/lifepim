# LifePIM Desktop networking

LifePIM Desktop is a single-owner application. Its browser UI is available
only on the same computer that runs LifePIM. Production can also accept
Pocket sync from the private LAN.

## Expected listener

Normal startup uses Waitress at:

```text
http://127.0.0.1:9741
```

`src\RUN_DESKTOP.BAT` and `src\run_waitress.py` reject wildcard, LAN and public
bind addresses. The Flask development server also runs without debug mode and
rejects a non-loopback configured host. Keep the browser UI off reverse
proxies, port forwards and public tunnels.

Verify the listener from PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 9741 -State Listen |
  Select-Object LocalAddress,LocalPort,OwningProcess
```

`LocalAddress` must be `127.0.0.1` (or IPv6 loopback `::1` if intentionally
configured), never `0.0.0.0`, `::` or a LAN address.

## Browser request restrictions

The app accepts `Host` values for `localhost`, `127.0.0.1` and `::1` only.
State-changing requests require CSRF tokens, and cross-site `Origin` or
`Sec-Fetch-Site` requests are rejected. Authentication remains required for the
private UI. These checks are defence in depth; loopback binding is the primary
network boundary.

## Pocket HTTPS

`RUN_DESKTOP.BAT` keeps companion routes disabled by default. The production
deploy enables Pocket and starts a dedicated Caddy instance bound to
`192.168.1.99:443` for clients on `192.168.1.0/24`. It accepts only the
allowlisted Pocket paths, strips browser cookies before proxying, and requires
a LifePIM password or pairing code for registration and a device token for
sync. The health endpoint returns basic status without credentials.

See [deployment setup](deploy.md) for the Private-profile firewall rule.
`scripts\prod\allow_lifepim_caddy_firewall.ps1` removes the obsolete firewall
rules from the older deployment.

## Manual second-device check

After production deploy, use Pocket on the same network to check the
connection at `192.168.1.99` and sign in. HTTP port 9741 must remain
unreachable from the LAN. Over LAN HTTPS, `/notes/` must return 404 and
`/api/pocket/v1/sync/manifest` without a device token must return 401.

## Local HTTP and cookies

Loopback HTTP is intentional. Session and remember-me cookies are HttpOnly and
SameSite=Lax. They are not marked Secure on the default HTTP endpoint because a
browser would then refuse to send them. If an operator deliberately supplies
loopback HTTPS, set `LIFEPIM_SECURE_COOKIES=1`.
