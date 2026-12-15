"""Arranca la API y las dos interfaces del proyecto.

Uso::

    python run.py

Luego abre http://127.0.0.1:8000
"""
import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    reload = os.environ.get("RELOAD", "1") == "1"
    uvicorn.run("backend.api:app", host="0.0.0.0", port=port, reload=reload)
