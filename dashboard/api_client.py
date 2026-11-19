"""Cliente HTTP para a API de métricas."""
import os
from typing import Any, Optional

import httpx

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")


class APIError(Exception):
    """Erro ao comunicar com a API."""


def _request(method: str, path: str, **kwargs) -> Any:
    try:
        with httpx.Client(base_url=API_URL, timeout=15.0) as client:
            response = client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise APIError(f"Falha ao chamar {path}: {exc}") from exc


def health() -> dict:
    return _request("GET", "/health")


def modelos_status() -> dict:
    return _request("GET", "/predictions/status")


def executions_summary(**params) -> dict:
    return _request("GET", "/analytics/executions/summary", params=params)


def executions_list(**params) -> list:
    return _request("GET", "/analytics/executions", params=params)


def builds_summary(**params) -> dict:
    return _request("GET", "/analytics/builds/summary", params=params)


def builds_list(**params) -> list:
    return _request("GET", "/analytics/builds", params=params)


def releases_list(**params) -> list:
    return _request("GET", "/analytics/releases", params=params)


def predictions_list(**params) -> list:
    return _request("GET", "/analytics/predictions", params=params)
