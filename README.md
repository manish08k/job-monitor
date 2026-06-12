# 🔭 Job Monitor

A production-ready async Python system that monitors **300–1,000 companies** for software engineering, AI/ML, GenAI, internship, new-grad, and quant job openings every 3 hours and sends **Telegram notifications** for newly discovered roles.

---

## Architecture

```
job_monitor/
├── main.py                    ← Entry point (async event loop)
├── cli.py                     ← Management CLI
├── config.yaml                ← All company & filter configuration
│
├── core/
│   ├── config.py              ← YAML + env-var config loader
│   ├── filters.py             ← Role & location matching
│   ├── scanner.py             ← Orchestrates all connectors
│   └── scheduler.py           ← APScheduler (3-hour + daily summary)
│
├── connectors/
│   ├── base.py                ← BaseConnector + JobPosting dataclass
│   ├── greenhouse.py          ← Greenhouse public board API
│   ├── lever.py               ← Lever public posting API
│   ├── ashby.py               ← Ashby job board API
│   ├── workday.py             ← Workday search API
│   ├── direct.py              ← Google, Microsoft, Amazon, Meta,
│   │                             Apple, NVIDIA, OpenAI, Anthropic, Databricks
│   ├── quant.py               ← Jane Street, Citadel, HRT, Two Sigma,
│   │                             Jump Trading, Optiver, IMC, DRW
│   ├── supplemental.py        ← Adzuna, The Muse, Jooble
│   └── playwright_fallback.py ← Browser automation (last resort)
│
├── storage/
│   ├── models.py              ← SQLAlchemy ORM (jobs, job_history,
│   │                             failed_sources, companies)
│   └── database.py            ← Async engine, upsert, stats helpers
│
├── notifications/
│   └── telegram.py            ← Telegram Bot API notifier
│
├── utils/
│   └── health.py              ← /health + /metrics HTTP endpoints
│
├── tests/                     ← pytest unit tests
├── deployment/
│   ├── DEPLOYMENT.md          ← VPS + Oracle Cloud guide
│   ├── job-monitor.service    ← systemd unit
│   └── setup_cron.sh          ← cron installer
│
├── Dockerfile
└── docker-compose.yml
```

---

## Quick Start

### 1. Get a Telegram bot

1. Message [@BotFather](https://t.me/BotFather) → `/newbot`
2. Copy the **bot token**
3. Add the bot to your channel/group and get the **chat ID**:
   ```
   https://api.telegram.org/bot<TOKEN>/getUpdates
   ```

### 2. Configure

```bash
cp .env.example .env
# Fill in TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
# Optionally add ADZUNA_APP_ID/KEY, JOOBLE_API_KEY

# Edit config.yaml to add/remove companies or adjust filters
```

### 3. Run with Docker Compose

```bash
docker compose up -d
docker compose logs -f app
```

### 4. Run bare-metal

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium --with-deps
python cli.py init-db
python main.py
```

---

## Adding Companies

Edit `config.yaml` – no code changes needed:

```yaml
# Add a Greenhouse company
greenhouse_companies:
  - { company: "My Startup", board_token: "mystartup" }

# Add a Lever company
lever_companies:
  - { company: "Another Co", slug: "anotherco" }
```

Find board tokens at:
- Greenhouse: `https://boards.greenhouse.io/<token>`
- Lever: `https://jobs.lever.co/<slug>`
- Ashby: `https://jobs.ashbyhq.com/<subdomain>`

---

## Connector Priority

| Priority | Type | Examples |
|---|---|---|
| 1 | ATS APIs | Greenhouse, Lever, Ashby |
| 2 | Workday API | Salesforce, Oracle, ServiceNow |
| 3 | Direct APIs | Google, Amazon, Meta, Apple |
| 4 | Quant Firm APIs | Jane Street, Citadel, HRT |
| 5 | Supplemental | Adzuna, The Muse, Jooble |
| 6 | Playwright | Any site without a public API |

---

## Telegram Notification Format

**Per job:**
```
🚀 New Job Found

🏢 Company: Anthropic
💼 Role: Research Engineer
📍 Location: San Francisco, CA (Remote OK)
📅 Posted: 2024-01-15

🔗 Apply Now
```

**After every scan:**
```
✅ Scan Complete

📡 Total Sources Checked: 87
🔍 Total Jobs Scanned: 4,231
🆕 New Jobs Found: 23
❌ Failed Sources: 2
```

**Daily digest (9 AM UTC):**
```
📊 Daily Job Summary — January 15, 2024

📋 Total Jobs Discovered (24h): 312

🤖 AI/ML Jobs: 89
💻 SDE Jobs: 143
📈 Quant Jobs: 18
🎓 Internships: 41
🆕 New Grad: 21

🏆 Top Hiring Companies:
  • Google (34)
  • Amazon (28)
  • Meta (19)
  • Anthropic (12)
  • Citadel (9)
```

---

## Configuration Reference

| Key | Description |
|---|---|
| `scheduler.interval_hours` | How often to scan (default: 3) |
| `scheduler.max_concurrent_connectors` | Parallel connector limit (default: 20) |
| `role_filters` | Job title substrings to include |
| `location_filters` | Location substrings to include |
| `telegram.daily_summary_hour` | Hour (UTC) to send daily digest |
| `playwright.enabled` | Enable browser fallback (default: true) |

---

## Health Check

```bash
curl http://localhost:8080/health   # {"status": "ok", "uptime_seconds": ...}
curl http://localhost:8080/metrics  # {"total_jobs_stored": ..., ...}
```

---

## CLI

```bash
python cli.py scan           # Run one full scan now
python cli.py summary        # Send daily summary now
python cli.py stats          # Show DB statistics
python cli.py test-telegram  # Send a test notification
python cli.py init-db        # Create DB tables
```

---

## Free API Keys

| Service | Sign Up | Free Tier |
|---|---|---|
| Adzuna | https://developer.adzuna.com/ | 250 req/month |
| The Muse | https://www.themuse.com/developers | No auth for basic |
| Jooble | https://jooble.org/api/ | Free on request |

---

## Performance

- **300–1,000 companies** scanned per run
- **~5–15 minutes** per full scan (async, semaphore-limited)
- **Zero duplicate notifications** (SHA-256 fingerprint deduplication)
- **< 512 MB RAM** typical usage
- **Playwright** only activates as a last resort

---

## License

MIT
