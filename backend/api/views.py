
import json
from pathlib import Path

from django.conf import settings
from django.http import JsonResponse

PROCESSED_DIR = Path(settings.BASE_DIR) / "processed"


def api_response(data, status=200):
    """Ensure every API response contains the mandatory handover reference."""
    response = {
        "handover_ref": "NOC-5194",
        **data,
    }
    return JsonResponse(response, status=status)


def load_json(filename):
    file_path = PROCESSED_DIR / filename

    if not file_path.exists():
        return None

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def health_check(request):
    return api_response({
        "status": "healthy",
        "message": "Telecom monitoring API is running",
    })


def traffic_data(request):
    data = load_json("traffic.json")

    if data is None:
        return api_response({
            "error": "Traffic data not generated yet",
        }, status=404)

    return api_response(data)


def incident_data(request):
    data = load_json("incidents.json")

    if data is None:
        return api_response({
            "error": "Incident data not generated yet",
        }, status=404)

    return api_response(data)


def sleeping_cells_data(request):
    data = load_json("sleeping_cells.json")

    if data is None:
        return api_response({
            "error": "Sleeping cell data not generated yet",
        }, status=404)

    return api_response(data)


def cell_status_data(request):
    data = load_json("cells_status.json")

    if data is None:
        return api_response({
            "error": "Cell status data not generated yet. Run the pipeline first.",
        }, status=404)

    return api_response(data)


def dashboard_summary(request):
    summary = load_json("summary.json")
    traffic = load_json("traffic.json")
    incidents = load_json("incidents.json")
    sleeping = load_json("sleeping_cells.json")
    cells_status = load_json("cells_status.json")

    required_files = [
        summary,
        traffic,
        incidents,
        sleeping,
        cells_status,
    ]

    if any(item is None for item in required_files):
        return api_response({
            "error": "Pipeline results are incomplete. Run the pipeline first.",
        }, status=404)

    return api_response({
        "summary": summary,
        "traffic": traffic,
        "incidents": incidents,
        "sleeping_cells": sleeping,
        "cells_status": cells_status,
    })
