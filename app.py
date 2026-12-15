"""Punto de entrada para Azure App Service / Oryx.

Permite que la plataforma detecte la aplicación FastAPI automáticamente.
La aplicación real vive en backend/api.py.
"""
from backend.api import app  # noqa: F401
