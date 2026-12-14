from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_check),

    path("traffic/", views.traffic_data),

    path("incidents/", views.incident_data),

    path("sleeping-cells/", views.sleeping_cells_data),

    path("summary/", views.dashboard_summary),
    path("cells/", views.cell_status_data, name="cell-status"),
]
