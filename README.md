# China Center Static Mirror

This repository contains a static mirror of the public `https://www.chinacenter.at/` site for local backup and redeployment.

## Rebuild the mirror

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python tools\mirror_site.py
```

## Run locally

```powershell
python dev_server.py
```

Then open `http://127.0.0.1:8000/`.

## Contact form delivery

The contact page now posts to `/api/contact`.

For real email delivery on Vercel, configure these environment variables from `.env.example`:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USER`
- `SMTP_PASS`
- `SMTP_SECURE`
- `CONTACT_TO`
- `CONTACT_FROM`

Default recipient is `info@chinacenter.at`.
