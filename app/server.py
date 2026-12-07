from __future__ import annotations

import base64
import io
import json
import os
import secrets
import threading
import time
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import qrcode
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    stream_with_context,
)
from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "cache"
TOKEN_FILE = ROOT / "token.json"
CREDENTIALS_FILE = ROOT / "credentials.json"
CONFIG_FILE = ROOT / "config.json"
PICKER_SCOPE = "https://www.googleapis.com/auth/photospicker.mediaitems.readonly"
PICKER_API = "https://photospicker.googleapis.com/v1"
PICKER_SESSION_FILE = CACHE_DIR / "picker_session.json"
SELECTION_FILE = CACHE_DIR / "google_selection.json"
BASE_URL_REFRESH_SECONDS = 40 * 60  # Google Picker media URLs last about 60 minutes.

# A small connection pool with bounded retries. This smooths over brief Wi-Fi,
# DNS and upstream CDN failures without restarting Flask or rebooting the Pi.
_HTTP = requests.Session()
_RETRY = Retry(
    total=3, connect=3, read=0, status=1,
    backoff_factor=0.35,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET", "HEAD"}),
    respect_retry_after_header=True,
    raise_on_status=False,
)
_ADAPTER = HTTPAdapter(max_retries=_RETRY, pool_connections=4, pool_maxsize=6)
_HTTP.mount("https://", _ADAPTER)
_HTTP.mount("http://", _ADAPTER)

CACHE_DIR.mkdir(exist_ok=True)

# Base URLs are intentionally kept in RAM only. They expire and are refreshed
# from the retained Picker session. Image bytes are streamed and never written
# to the Pi's filesystem.
_MEDIA_URLS: dict[str, dict] = {}
_MEDIA_URLS_REFRESHED_AT = 0.0
_MEDIA_LOCK = threading.RLock()

# IP-derived location is approximate and held in memory for six hours.
# The geolocation provider sees the Pi's public egress IP, not its LAN address.
_IP_LOCATION: dict | None = None
_IP_LOCATION_AT = 0.0
_IP_LOCATION_LOCK = threading.RLock()
IP_LOCATION_TTL_SECONDS = 6 * 60 * 60


def load_config():
    try:
        return json.loads(CONFIG_FILE.read_text())
    except Exception:
        return {}


def save_config(data):
    CONFIG_FILE.write_text(json.dumps(data, indent=2))
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass


config = load_config()
app = Flask(__name__)
app.secret_key = config.get("secret_key") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024


def read_selection_metadata():
    try:
        data = json.loads(SELECTION_FILE.read_text())
        items = data.get("items", [])
        if not isinstance(items, list):
            return {"session_id": None, "expire_time": None, "items": []}
        return data
    except (OSError, ValueError, TypeError):
        return {"session_id": None, "expire_time": None, "items": []}


def write_selection_metadata(data):
    # This file stores only IDs and descriptive metadata, never photo bytes
    # or expiring Google media URLs.
    temporary = SELECTION_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2))
    os.chmod(temporary, 0o600)
    temporary.replace(SELECTION_FILE)


def google_flow(state=None, code_verifier=None):
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            "credentials.json is missing. See Google Photos setup in README.md"
        )
    flow = Flow.from_client_secrets_file(
        str(CREDENTIALS_FILE),
        scopes=[PICKER_SCOPE],
        state=state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=True,
    )
    flow.redirect_uri = "http://localhost:5000/oauth2callback"
    return flow


def google_credentials():
    if not TOKEN_FILE.exists():
        return None
    try:
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), [PICKER_SCOPE])
        if creds.expired and creds.refresh_token:
            creds.refresh(GoogleRequest())
            TOKEN_FILE.write_text(creds.to_json())
            os.chmod(TOKEN_FILE, 0o600)
        return creds if creds.valid else None
    except Exception:
        app.logger.exception("Unable to load or refresh Google OAuth credentials")
        return None


def google_request(method, endpoint, **kwargs):
    creds = google_credentials()
    if not creds:
        raise RuntimeError("Google Photos is not connected. Connect it in Settings first.")

    headers = dict(kwargs.pop("headers", {}))
    headers["Authorization"] = f"Bearer {creds.token}"
    response = _HTTP.request(method, endpoint, headers=headers, timeout=(8, 30), **kwargs)
    if response.status_code >= 400:
        detail = response.text[:500]
        response.close()
        raise RuntimeError(f"Google Photos API returned {response.status_code}: {detail}")
    return response


def list_picker_items(session_id):
    items = []
    page_token = None
    while True:
        params = {"sessionId": session_id, "pageSize": 100}
        if page_token:
            params["pageToken"] = page_token
        data = google_request("GET", f"{PICKER_API}/mediaItems", params=params).json()
        items.extend(data.get("mediaItems", []))
        page_token = data.get("nextPageToken")
        if not page_token:
            return items


def parse_expire_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError):
        return None


def refresh_picker_urls(force=False):
    """Refresh temporary Google base URLs into RAM; never persist them."""
    global _MEDIA_URLS, _MEDIA_URLS_REFRESHED_AT

    with _MEDIA_LOCK:
        now = time.time()
        metadata = read_selection_metadata()
        session_id = metadata.get("session_id")
        if not session_id:
            raise RuntimeError("No Google Photos selection yet. Select photos in Settings.")
        expiry_epoch = parse_expire_time(metadata.get("expire_time"))
        if expiry_epoch is not None and expiry_epoch <= now:
            _MEDIA_URLS = {}
            _MEDIA_URLS_REFRESHED_AT = 0.0
            raise RuntimeError(
                "Your Google Photos selection has expired. Open Settings and select photos again."
            )
        if _MEDIA_URLS and not force and now - _MEDIA_URLS_REFRESHED_AT < BASE_URL_REFRESH_SECONDS:
            return

        try:
            session_info = google_request("GET", f"{PICKER_API}/sessions/{session_id}").json()
        except RuntimeError as exc:
            message = str(exc).lower()
            if "403" in message or "permission_denied" in message or "not_found" in message:
                raise RuntimeError(
                    "Google Photos no longer provides access to this Picker selection. "
                    "Open Settings and select photos again."
                ) from exc
            raise
        expire_time = session_info.get("expireTime")
        expiry_epoch = parse_expire_time(expire_time)
        if expiry_epoch is not None and expiry_epoch <= time.time():
            _MEDIA_URLS = {}
            _MEDIA_URLS_REFRESHED_AT = 0.0
            raise RuntimeError(
                "Your Google Photos selection has expired. Open Settings and select photos again."
            )
        if not session_info.get("mediaItemsSet"):
            raise RuntimeError("Google Photos selection is not complete. Finish selecting photos first.")

        picked = list_picker_items(session_id)
        new_urls = {}
        public_items = []
        for item in picked:
            media = item.get("mediaFile", {})
            mime_type = media.get("mimeType", "")
            media_id = item.get("id")
            base_url = media.get("baseUrl")
            if not media_id or not base_url or not mime_type.startswith("image/"):
                continue
            # Only this in-memory map holds expiring base URLs.
            new_urls[media_id] = {"base_url": base_url, "mime_type": mime_type}
            public_items.append(
                {
                    "id": media_id,
                    "mimeType": mime_type,
                    "createTime": item.get("createTime", ""),
                    "filename": media.get("filename", ""),
                }
            )

        _MEDIA_URLS = new_urls
        _MEDIA_URLS_REFRESHED_AT = time.time()
        metadata["expire_time"] = expire_time
        metadata["items"] = public_items
        write_selection_metadata(metadata)


def get_current_photos(force_refresh=False):
    refresh_picker_urls(force=force_refresh)
    metadata = read_selection_metadata()
    return metadata.get("items", [])


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/settings")
def settings():
    return render_template("settings.html")


@app.get("/api/config")
def api_config():
    c = load_config()
    keys = [
        "latitude", "longitude", "location_label", "slide_seconds", "transition_ms",
        "sleep_enabled", "sleep_time", "wake_time", "orientation",
        "weather_location_mode", "clock_format",
    ]
    result = {key: c.get(key) for key in keys}
    result["weather_location_mode"] = result.get("weather_location_mode") or "ip"
    result["clock_format"] = result.get("clock_format") if result.get("clock_format") in ("12h", "24h") else "24h"
    return jsonify(result)


@app.post("/api/config")
def update_config():
    data = request.get_json(force=True)
    c = load_config()
    allowed = [
        "latitude", "longitude", "location_label", "slide_seconds", "transition_ms",
        "sleep_enabled", "sleep_time", "wake_time", "orientation",
        "weather_location_mode", "clock_format",
    ]
    for key in allowed:
        if key in data:
            c[key] = data[key]
    if c.get("clock_format") not in ("12h", "24h"):
        c["clock_format"] = "24h"
    save_config(c)
    return jsonify({"ok": True})


@app.get("/api/photos")
def api_photos():
    try:
        photos = get_current_photos()
        return jsonify({"source": "google_photos_stream", "photos": photos, "local_storage": False})
    except Exception as exc:
        return jsonify({"photos": [], "local_storage": False, "error": str(exc)}), 409


@app.get("/api/google/photo/<path:media_id>")
def stream_google_photo(media_id):
    """Stream a selected image through PiFrame without writing it to disk."""
    if len(media_id) > 512:
        abort(404)
    try:
        refresh_picker_urls()
        record = _MEDIA_URLS.get(media_id)
        if not record:
            # The selection may have changed, or this process may have restarted.
            refresh_picker_urls(force=True)
            record = _MEDIA_URLS.get(media_id)
        if not record:
            abort(404)

        # Ambient backdrop uses a deliberately smaller source; the sharp
        # foreground stream remains capped at 1024x1024. Both are streamed only.
        suffix = "=w384-h600" if request.args.get("ambient") == "1" else "=w1024-h1024"
        upstream = None
        last_error = None
        for url_attempt in range(2):
            record = _MEDIA_URLS.get(media_id)
            if not record:
                refresh_picker_urls(force=True)
                record = _MEDIA_URLS.get(media_id)
            if not record:
                raise RuntimeError("Photo is no longer available. Reselect photos in Settings.")

            # Never forward the OAuth bearer token to an unexpected host.
            host = (urlparse(record["base_url"]).hostname or "").lower()
            if not (host == "googleusercontent.com" or host.endswith(".googleusercontent.com")):
                raise RuntimeError("Google Photos returned an unexpected media host.")

            try:
                upstream = google_request("GET", record["base_url"] + suffix, stream=True)
                break
            except RuntimeError as exc:
                last_error = exc
                message = str(exc).lower()
                # Refresh a possibly stale media URL once for authorization/not-found
                # responses. A transient connection error is retried by the HTTP pool.
                if url_attempt == 0 and any(code in message for code in ("401", "403", "404", "410")):
                    refresh_picker_urls(force=True)
                    continue
                raise
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = exc
                app.logger.warning(
                    "Google Photos CDN connection unavailable for media %s (%s); bounded retries exhausted.",
                    media_id[:10], type(exc).__name__,
                )
                raise RuntimeError(
                    "Google Photos image server is temporarily unreachable from the Raspberry Pi. "
                    "PiFrame will retry automatically; check the Pi's route to lh3.googleusercontent.com."
                ) from exc
        if upstream is None:
            raise RuntimeError("Google Photos image URL could not be refreshed.") from last_error
        content_type = upstream.headers.get("Content-Type", record.get("mime_type", "image/jpeg"))
        if not content_type.startswith("image/"):
            upstream.close()
            abort(415)

        def generate():
            try:
                for chunk in upstream.iter_content(chunk_size=32 * 1024):
                    if chunk:
                        yield chunk
            finally:
                upstream.close()

        headers = {
            "Cache-Control": "private, no-store, no-cache, max-age=0, must-revalidate",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        }
        return Response(stream_with_context(generate()), content_type=content_type, headers=headers)
    except Exception as exc:
        detail = str(exc)
        app.logger.warning(
            "Google Photos stream failed for media %s (%s).",
            media_id[:10], type(exc).__name__,
        )
        reselect = any(term in detail.lower() for term in ("selection has expired", "reselect photos"))
        status = 503 if "temporarily unreachable" in detail.lower() else 502
        safe_message = detail if reselect else (
            detail if "temporarily unreachable" in detail.lower()
            else "Unable to stream this photo right now. PiFrame will retry automatically."
        )
        return jsonify({"error": safe_message, "reselect_required": reselect}), status


def detect_ip_location(force=False):
    """Resolve approximate city coordinates from the Pi's public IP; cache in RAM."""
    global _IP_LOCATION, _IP_LOCATION_AT
    with _IP_LOCATION_LOCK:
        now = time.time()
        if _IP_LOCATION and not force and now - _IP_LOCATION_AT < IP_LOCATION_TTL_SECONDS:
            return dict(_IP_LOCATION)

        # ipwho.is uses the caller's public IP when no IP is supplied.
        response = _HTTP.get("https://ipwho.is/", timeout=(5, 10))
        response.raise_for_status()
        payload = response.json()
        if not payload.get("success", False):
            raise RuntimeError(payload.get("message", "IP geolocation was unsuccessful"))

        latitude = float(payload["latitude"])
        longitude = float(payload["longitude"])
        if not (math.isfinite(latitude) and math.isfinite(longitude)
                and -90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise RuntimeError("IP geolocation returned invalid coordinates")

        timezone_data = payload.get("timezone") or {}
        city_parts = [payload.get("city"), payload.get("region"), payload.get("country")]
        location = ", ".join(part for part in city_parts if part)
        _IP_LOCATION = {
            "latitude": latitude,
            "longitude": longitude,
            "location": location or "Approximate IP location",
            "timezone": timezone_data.get("id") if isinstance(timezone_data, dict) else None,
            "source": "public_ip",
            "approximate": True,
        }
        _IP_LOCATION_AT = now
        return dict(_IP_LOCATION)


@app.get("/api/location")
def api_location():
    try:
        return jsonify({"available": True, **detect_ip_location()})
    except Exception as exc:
        return jsonify({"available": False, "message": str(exc)}), 503


@app.post("/api/location/refresh")
def refresh_location():
    try:
        return jsonify({"available": True, **detect_ip_location(force=True)})
    except Exception as exc:
        return jsonify({"available": False, "message": str(exc)}), 503


@app.get("/api/weather")
def weather():
    c = load_config()
    mode = c.get("weather_location_mode") or "ip"
    try:
        if mode == "manual" and c.get("latitude") is not None and c.get("longitude") is not None:
            lat, lon = float(c["latitude"]), float(c["longitude"])
            location = c.get("location_label") or "Configured location"
            location_source = "manual"
        else:
            detected = detect_ip_location()
            lat, lon = detected["latitude"], detected["longitude"]
            location = detected["location"]
            location_source = "public_ip"

        r = _HTTP.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code",
                "timezone": "auto",
            },
            timeout=(5, 12),
        )
        r.raise_for_status()
        data = r.json().get("current", {})
        return jsonify(
            {
                "available": True,
                "temperature": round(data.get("temperature_2m", 0)),
                "feels_like": round(data.get("apparent_temperature", 0)),
                "humidity": data.get("relative_humidity_2m"),
                "code": data.get("weather_code"),
                "location": location,
                "location_source": location_source,
                "approximate_location": location_source == "public_ip",
            }
        )
    except Exception as exc:
        return jsonify({"available": False, "message": str(exc)})


@app.get("/api/google/status")
def google_status():
    selection = read_selection_metadata()
    return jsonify(
        {
            "connected": google_credentials() is not None,
            "configured": CREDENTIALS_FILE.exists(),
            "selected_photos": len(selection.get("items", [])),
            "source": "Google Photos online stream",
            "local_image_storage": False,
            "selection_expire_time": selection.get("expire_time"),
        }
    )


@app.get("/google/connect")
def google_connect():
    try:
        flow = google_flow()
        authorization_url, state = flow.authorization_url(
            access_type="offline", include_granted_scopes="true", prompt="consent"
        )
        session["oauth_state"] = state
        session["oauth_code_verifier"] = flow.code_verifier
        return redirect(authorization_url)
    except Exception as exc:
        return f"<h2>Google Photos setup required</h2><p>{exc}</p><p>See README.md.</p>", 400


@app.get("/oauth2callback")
def oauth_callback():
    try:
        verifier = session.get("oauth_code_verifier")
        if not verifier:
            raise RuntimeError("PKCE verifier missing. Restart Google sign-in from PiFrame Settings.")
        flow = google_flow(state=session.get("oauth_state"), code_verifier=verifier)
        flow.fetch_token(authorization_response=request.url)
        creds = flow.credentials
        TOKEN_FILE.write_text(creds.to_json())
        os.chmod(TOKEN_FILE, 0o600)
        session.pop("oauth_state", None)
        session.pop("oauth_code_verifier", None)
        return redirect("/settings?google=connected")
    except Exception as exc:
        app.logger.exception("Google OAuth callback failed")
        return f"<h2>Google authorization failed</h2><pre>{exc}</pre>", 400


@app.post("/api/google/pick")
def google_pick():
    try:
        result = google_request("POST", f"{PICKER_API}/sessions", json={}).json()
        session_id = result["id"]
        PICKER_SESSION_FILE.write_text(json.dumps({"id": session_id, "created": time.time()}))
        os.chmod(PICKER_SESSION_FILE, 0o600)
        uri = result["pickerUri"]
        qr = qrcode.make(uri)
        buf = io.BytesIO()
        qr.save(buf, format="PNG")
        return jsonify(
            {
                "session_id": session_id,
                "picker_uri": uri,
                "qr": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
            }
        )
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/google/import")
def google_finish_selection():
    """Finish the picker flow and retain IDs only; do not download image data."""
    global _MEDIA_URLS, _MEDIA_URLS_REFRESHED_AT
    try:
        if not PICKER_SESSION_FILE.exists():
            raise RuntimeError("No active Google Photos picker session. Start a new selection.")
        session_id = json.loads(PICKER_SESSION_FILE.read_text())["id"]
        deadline = time.time() + 300
        session_info = {}
        while time.time() < deadline:
            session_info = google_request("GET", f"{PICKER_API}/sessions/{session_id}").json()
            if session_info.get("mediaItemsSet"):
                break
            poll = session_info.get("pollingConfig", {})
            interval = poll.get("pollInterval", "3s")
            try:
                delay = min(max(float(interval.rstrip("s")), 2), 10)
            except (TypeError, ValueError):
                delay = 3
            time.sleep(delay)
        else:
            raise RuntimeError("Picker timed out. Start a new selection and try again.")

        picked = list_picker_items(session_id)
        metadata_items = []
        new_urls = {}
        for item in picked:
            media = item.get("mediaFile", {})
            media_id = item.get("id")
            mime_type = media.get("mimeType", "")
            base_url = media.get("baseUrl")
            if not media_id or not base_url or not mime_type.startswith("image/"):
                continue
            metadata_items.append(
                {
                    "id": media_id,
                    "mimeType": mime_type,
                    "createTime": item.get("createTime", ""),
                    "filename": media.get("filename", ""),
                }
            )
            new_urls[media_id] = {"base_url": base_url, "mime_type": mime_type}

        _MEDIA_URLS = new_urls
        _MEDIA_URLS_REFRESHED_AT = time.time()
        previous_selection = read_selection_metadata()
        selection = {
            "session_id": session_id,
            "expire_time": session_info.get("expireTime"),
            "items": metadata_items,
        }
        write_selection_metadata(selection)
        old_session_id = previous_selection.get("session_id")
        if old_session_id and old_session_id != session_id:
            try:
                google_request("DELETE", f"{PICKER_API}/sessions/{old_session_id}")
            except Exception:
                app.logger.info("Previous Picker session could not be cleaned up")
        PICKER_SESSION_FILE.unlink(missing_ok=True)
        return jsonify(
            {
                "selected": len(metadata_items),
                "downloaded": 0,
                "local_image_storage": False,
                "message": "Selection saved as metadata only. Images will stream from Google Photos.",
                "expire_time": selection["expire_time"],
            }
        )
    except Exception as exc:
        app.logger.exception("Google Photos selection failed")
        return jsonify({"error": str(exc)}), 400


@app.get("/health")
def health():
    selection = read_selection_metadata()
    return jsonify(
        {
            "ok": True,
            "selected_photos": len(selection.get("items", [])),
            "image_storage": "none",
            "time": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True)
