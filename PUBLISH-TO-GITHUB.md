# Publish the PiFrame hardening bundle to GitHub

The ZIP contains the tested app source payload and deployment files. It contains no `credentials.json`, `token.json`, personal `config.json`, photo archive, virtual environment or local logs.

## On macOS

1. Download `PiFrame-GitHub-Hardening-Update.zip` from this conversation.
2. Unzip it and update your local clone of `sudhanshushekhar88/RPi-PiFrame`:

```bash
mkdir -p /tmp/piframe-github-update
unzip ~/Downloads/PiFrame-GitHub-Hardening-Update.zip -d /tmp/piframe-github-update
cd /path/to/RPi-PiFrame
git switch main
git pull --ff-only origin main
rsync -av /tmp/piframe-github-update/piframe-release-bundle/ ./
git status --short
```

Check that `release/piframe-app-source.tar.gz` appears in the status and that no credentials, token files, personal config, photos or virtual environment are staged.

3. Commit and push:

```bash
git add README.md install.sh requirements.txt config.example.json app/wsgi.py release/ scripts/ systemd/ docs/NETWORK_SECURITY.md PUBLISH-TO-GITHUB.md
git commit -m "Add Pi 3B+ app payload and loopback-only Gunicorn deployment"
git push origin main
```

If `git pull --ff-only` reports local changes or divergence, stop and review `git status` rather than force-pushing.

## Fresh install after the update is pushed

On a fresh Raspberry Pi OS 64-bit Desktop install for Raspberry Pi 3B+:

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/sudhanshushekhar88/RPi-PiFrame.git
cd RPi-PiFrame
chmod +x install.sh
sudo ./install.sh
```

Configure a separate Google Cloud OAuth client for your own installation. Never add OAuth credentials or tokens to Git.

The first run must still be tested on a clean microSD card before tagging a public release.
