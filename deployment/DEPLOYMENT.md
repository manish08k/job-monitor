# Deployment Guide

## Option A – Docker Compose (recommended)

### Prerequisites
- VPS or Oracle Cloud VM (2 GB RAM, 1 vCPU minimum)
- Docker + Docker Compose installed
- PostgreSQL (managed by Docker Compose)

### Steps

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USER/job-monitor.git /opt/job-monitor
cd /opt/job-monitor

# 2. Create environment file
cp .env.example .env
nano .env          # fill in TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, API keys

# 3. Start services
docker compose up -d

# 4. Check logs
docker compose logs -f app

# 5. Test Telegram
docker compose exec app python cli.py test-telegram
```

---

## Option B – Oracle Cloud Free Tier (Always Free VM)

### VM Setup
1. Create an **Ampere A1 VM** (4 OCPU / 24 GB RAM – free tier limit).
2. Open ports 8080 (health check) in the Security List.
3. SSH in: `ssh ubuntu@<public-ip>`

### Install Docker
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker ubuntu
newgrp docker
```

### Deploy
Follow **Option A** steps above.

### Enable auto-restart on reboot
```bash
sudo systemctl enable docker
# Docker Compose services auto-restart because of `restart: unless-stopped`
```

---

## Option C – Bare-metal / VPS without Docker

### Setup
```bash
# 1. Install system dependencies
sudo apt update && sudo apt install -y python3.12 python3.12-venv libpq-dev postgresql

# 2. Create app user
sudo useradd -r -m -s /bin/bash jobmonitor
sudo -i -u jobmonitor

# 3. Clone & virtualenv
git clone https://github.com/YOUR_USER/job-monitor.git /opt/job-monitor
cd /opt/job-monitor
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium --with-deps

# 4. Configure
cp .env.example .env && nano .env
cp config.yaml config.yaml   # edit as needed

# 5. Init DB
python cli.py init-db

# 6. Install systemd service
sudo cp deployment/job-monitor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now job-monitor

# Check status
sudo systemctl status job-monitor
sudo journalctl -u job-monitor -f
```

---

## GitHub Actions Auto-Deploy

Add these secrets to your GitHub repository (**Settings → Secrets → Actions**):

| Secret | Value |
|---|---|
| `VPS_HOST` | Your server IP or hostname |
| `VPS_USER` | SSH username (e.g. `ubuntu`) |
| `VPS_SSH_KEY` | Private SSH key content |
| `VPS_PORT` | SSH port (default 22) |

Every push to `main` will:
1. Run tests
2. Build and push a Docker image to GitHub Container Registry
3. SSH into your VPS and run `docker compose up -d`

---

## Health Check

```bash
curl http://localhost:8080/health
# {"status": "ok", "uptime_seconds": 3600.0, ...}

curl http://localhost:8080/metrics
# {"total_jobs_stored": 1234, "jobs_notified": 456, ...}
```

---

## CLI Reference

```bash
python cli.py scan           # Run one full scan immediately
python cli.py summary        # Send today's daily summary to Telegram
python cli.py stats          # Print DB statistics to console
python cli.py test-telegram  # Send a test Telegram message
python cli.py init-db        # Create/migrate database tables
```
