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
python -m http.server 8000
```

Then open `http://127.0.0.1:8000/`.
