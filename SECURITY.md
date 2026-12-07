# Security and Privacy

## Secrets

Never commit:
- Google OAuth client secrets or token/refresh-token files.
- API keys, passwords, private keys or session cookies.
- Local configuration containing user identity, addresses or network details.
- Personal photographs, temporary photo URLs, logs containing sensitive URLs, or backups.

The installer excludes common local secret/runtime files when copying the repository into the application directory. Keep the repository free of secrets as well.

## Network exposure

- PiFrame is a loopback-only application for the local kiosk; it is not intended for LAN clients.
- The production Gunicorn service binds only to `127.0.0.1:5000`. Do not expose port 5000 to a LAN or the public internet.
- The WSGI layer rejects non-loopback clients and requires a same-origin `Origin` header for every state-changing request.
- Do not forward the OAuth callback or Flask port through a router.
- Use SSH or Raspberry Pi Connect for administration; enable SSH only with strong authentication and prefer SSH keys.

## OAuth

- Use the least-privilege scopes supported by Google's currently documented Photos Picker APIs.
- Use the exact redirect URI configured in the OAuth client.
- Do not enable insecure OAuth transport bypasses on a public network.
- Revoke compromised credentials immediately in Google Cloud Console.

## Application process

The systemd unit is configured with basic hardening. Review service permissions if the application needs additional write paths. Do not run the Flask service as root.

## Photo handling

PiFrame is designed to stream selected images and avoid maintaining a local photo library. Network, browser and OS caches may hold transient data. Users should understand that cloud APIs and local browser memory are involved.

## Reporting

Report security problems privately to the repository owner rather than publishing working credentials, tokens or exploit details in a public issue.
