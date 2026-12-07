# Google Photos Setup

PiFrame uses the **Google Photos Picker API** so each user explicitly chooses which items are shared with the frame. It does not use the retired broad Photos Library read scopes.

Official documentation:
- [Google Photos APIs overview](https://developers.google.com/photos/overview/about)
- [Configure your app](https://developers.google.com/photos/overview/configure-your-app)
- [Picker API: get started](https://developers.google.com/photos/picker/guides/get-started-picker)
- [Picker API: sessions](https://developers.google.com/photos/picker/guides/sessions)
- [Picker API: media items](https://developers.google.com/photos/picker/guides/media-items)
- [Google Photos authorization scopes](https://developers.google.com/photos/overview/authorization)
- [Google OAuth 2.0 web-server flow](https://developers.google.com/identity/protocols/oauth2/web-server)

## Important API requirements

- Use the scope `https://www.googleapis.com/auth/photospicker.mediaitems.readonly` for Picker sessions and selected media items.
- Google Photos APIs require user OAuth. Service accounts are not supported.
- The old broad Library scopes `photoslibrary.readonly`, `photoslibrary.sharing` and `photoslibrary` were removed on March 31, 2025. Use Picker for selecting a user's existing library photos.
- Google states that apps accessing Photos APIs must complete OAuth verification to remove the unverified-app experience before public launch. Review current Google verification requirements and usage policy before distributing.
- Choose the correct OAuth client ID carefully: Picker resources created with one client ID are not accessible through a different client ID.
- Picker media base URLs are temporary (typically up to 60 minutes) and require a valid OAuth bearer token when retrieving the media bytes. PiFrame refreshes its cached media URLs while its Picker session is valid; expired selection sessions may need the user to select photos again.

## Configure a Google Cloud project

1. Create or select a Google Cloud project.
2. Enable the Google Photos Picker API in APIs & Services.
3. Configure the OAuth consent screen and provide the required app information.
4. While the OAuth app is in Testing, add the Google accounts that will test it.
5. Create the OAuth client for the application flow used by PiFrame.
6. Add the exact redirect URI used by the installed application: `http://localhost:5000/oauth2callback`.
7. Download the client JSON and transfer it securely to the Pi.
8. Complete the authorization locally using the PiFrame settings page.
9. Use the Google Photos Picker link or QR code to choose the photographs for the frame.

Google's Photos API configuration guide distinguishes the Google Photos Picker API from the unrelated Google Picker API. Enable the correct Photos API.

## Secret and token placement

The application uses local runtime paths:
- `/home/<user>/piframe/credentials.json`
- `/home/<user>/piframe/token.json`
- `/home/<user>/piframe/config.json`

Protect them:
```bash
sudo chown <user>:<user> /home/<user>/piframe/credentials.json
sudo chown <user>:<user> /home/<user>/piframe/token.json
sudo chmod 600 /home/<user>/piframe/credentials.json
sudo chmod 600 /home/<user>/piframe/token.json
sudo chmod 600 /home/<user>/piframe/config.json
```

Never commit OAuth client files, client secrets, access/refresh tokens, local config, photos or logs containing credentials. If a credential is exposed, revoke it in Google Cloud Console and issue a replacement.

## Local OAuth callback security

The reference app uses a localhost HTTP callback. The installer sets `OAUTHLIB_INSECURE_TRANSPORT=1` only for the loopback-only Gunicorn process. The production service binds to IPv4 loopback at `127.0.0.1:5000`; it does not open an IPv6 listener. Its WSGI layer rejects non-loopback clients and unexpected hosts, and requires a same-origin `Origin` header on every state-changing request.

Do not bind port 5000 to `0.0.0.0`, a LAN address or the public internet while using this local HTTP exception. IPv6 loopback is not required. PiFrame is designed as a local kiosk, not a LAN-facing service. Any remote deployment requires a separately designed authenticated HTTPS setup and removal of the insecure-transport exception.

## Online-only image delivery

PiFrame uses the Picker API to retrieve selected item metadata, then streams media bytes when needed. It does not intentionally archive original photos to the Pi. Browser memory, kernel buffers and transient network caches still exist; online-only refers to the application's storage behaviour, not the absence of all transient buffering.

Test both:
- Picker session and selected-media metadata.
- Actual media stream response from the PiFrame photo endpoint.

A working OAuth connection does not prove that the Google media CDN is currently reachable.

## Troubleshooting

- **Unverified app warning:** review Google's OAuth verification process and required app details.
- **OAuth state/callback error:** use `http://localhost:5000/` consistently for the settings session and redirect callback; do not mix `localhost` and `127.0.0.1` in the same browser OAuth flow.
- **Expired media URL:** allow PiFrame to refresh it; if the Picker session itself expired, select the photos again.
- **HTTP 403:** verify the enabled API, OAuth scope, consent, user access and Google policy status.
- **HTTP 429:** check quota usage and reduce polling/request frequency; use bounded backoff.
- **HTTP 5xx / route errors:** distinguish upstream CDN/network routing problems from OAuth errors. Check DNS and outbound connectivity without revealing tokens.
