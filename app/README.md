# PiFrame application source

This directory must contain the validated application implementation:

- `server.py`
- `templates/`
- `static/`

The source for the verified device is currently maintained on the Raspberry Pi at `local PiFrame application directory/`.

**Do not replace this application with a placeholder.** Before the public one-command installer is ready, publish the tested app source from the device into this directory, after reviewing it for personal identifiers, secrets, hard-coded LAN addresses, and local paths.

The installer deliberately aborts if `app/server.py` is missing.
