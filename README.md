# AlertOnDown Python SDK (`alertondown`)

Zero-dependency Python 3.9+ SDK & `@heartbeat` decorator for [AlertOnDown.com](https://alertondown.com) — global multi-ASN uptime monitoring, cron/ETL dead-man's-switch alerts, deploy markers, and free edge diagnostics.

## Install

```bash
pip install git+https://github.com/dubeychandan996/alertondown-python.git
# (or once published on PyPI: pip install alertondown)
```

## 1. `@heartbeat` Decorator for Celery, Airflow, FastAPI & Cron Scripts (No API Key Needed)

Works on both **sync** and **`async def`** functions — automatically sends `/start`, records real runtime `durationMs` on success, or triggers an immediate `/fail` incident with the exception message:

```python
from alertondown import heartbeat, Heartbeat

@heartbeat("hb_your_monitor_token")
def nightly_warehouse_sync():
    # Your ETL, pg_dump, Airflow task, or ML pipeline
    sync_billing_tables()

# Or use as a context manager:
with Heartbeat("hb_your_monitor_token"):
    run_cleanup()
```

## 2. Monitors, Incidents & CI/CD Deploy Markers

```python
from alertondown import AlertOnDown

aod = AlertOnDown(api_key="aod_mcp_your_key")  # or reads ALERTONDOWN_API_KEY

aod.record_deploy("Release v3.1.0", version="v3.1.0", environment="production")
monitors = aod.list_monitors()
```

## 3. Free Edge Diagnostics (Zero Signup)

```python
from alertondown import AlertOnDown

aod = AlertOnDown()
print(aod.check_http("https://alertondown.com")["data"]["waterfall"])
print(aod.check_headers("https://alertondown.com")["data"]["grade"])
```

## Links

- Free Workspace (25 Monitors): [alertondown.com](https://alertondown.com)
- REST API v1, OpenAPI 3.1 & OAuth 2.1 MCP Docs: [alertondown.com/docs/api](https://alertondown.com/docs/api)
- Node/TS SDK (`@alertondown/sdk`): [npmjs.com/package/@alertondown/sdk](https://www.npmjs.com/package/@alertondown/sdk)
- Terminal CLI (`@alertondown/cli`): [npmjs.com/package/@alertondown/cli](https://www.npmjs.com/package/@alertondown/cli)
- Terraform & OpenTofu Provider: [dubeychandan996/terraform-provider-alertondown](https://github.com/dubeychandan996/terraform-provider-alertondown)
