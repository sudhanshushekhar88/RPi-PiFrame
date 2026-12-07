# Google Photos Setup

PiFrame's photo selection and delivery depends on Google's current Photos API product and policy requirements. API names, scopes, access requirements and verification rules can change. Always check Google's current official documentation before creating a project or deploying the application.

## Overview

1. Create or select a project in Google Cloud Console.
2. Enable the Google Photos Picker API (or the currently documented API product that provides user-selected media).
3. Configure the OAuth consent screen and add the required test users while the app is in testing.
4. Create an OAuth client appropriate for the PiFrame's documented redirect flow.
5. Download the OAuth client JSON to the Pi.
6. Run PiFrame's setup/authorization flow locally and complete consent in a trusted browser.
7. Verify connection and selected-item count in the PiFrame UI.

Official starting points:
- Google Photos APIs overview: https://developers.google.com/photos
- Google Photos Picker API: https://developers.google.com/photos/picker
- Google OAuth 2.0: https://developers.google.com/identity/protocols/oauth2

## Credentials and token placement

The local install may need an OAuth client file and a refresh/access token file. These are private secrets.

- Keep them under the PiFrame application directory with owner set to the service user.
- Restrict permissions (typically `chmod 600`).
- Never commit OAuth client secrets, refresh tokens, access tokens or downloaded photo content to Git.
- Do not send credentials or token contents in issue reports or screenshots.
- If a credential is accidentally published, revoke it in Google Cloud Console and create a replacement.

The repository intentionally does not include a client secret or a user token. Obtain these from your own Google Cloud project.

## Redirect URI and local authorization

Use the exact redirect URI shown by the current application implementation and Google Cloud Console. The URI registered in Google must exactly match the callback used by the app.

The reference build previously used a local callback. OAuth insecure-transport bypasses are not a production security measure. Do not set `OAUTHLIB_INSECURE_TRANSPORT=1` for a callback exposed over a network or for a public-facing service. Prefer HTTPS or the secure local authorization method supported by the current OAuth library and Google's policy.

## API behavior and online-only design

PiFrame is intended to stream selected photos rather than create a local photo library. Temporary browser/network buffers and operating-system caches may still exist; "online-only" means the application does not intentionally archive photo originals to its local photos directory.

Check the live API response and application diagnostics:
- OAuth connection state.
- Picker/session expiry.
- Selected media count.
- Photo metadata retrieval.
- Photo stream endpoint response.
- Weather endpoint response.

A successful metadata response does not prove the media CDN is reachable. Test the actual image stream over the network.

## Troubleshooting

- **OAuth consent failure:** verify OAuth client type, redirect URI, consent screen status, API enablement and test-user registration.
- **Expired selection/session:** repeat the Picker selection process if Google's session has expired.
- **Photo stream 5xx / route errors:** distinguish an upstream Google CDN/network route problem from OAuth errors. Test DNS and connectivity without exposing tokens.
- **API permission errors:** verify current API scopes and policies. Do not assume legacy broad Photos Library scopes remain supported.
