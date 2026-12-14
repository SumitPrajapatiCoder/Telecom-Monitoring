
import json

with open("processed/incidents.json", encoding="utf-8") as f:
    data = json.load(f)

print("Total incidents:", len(data["incidents"]))

print("\nIncidents with missing cell IDs:")

for incident in data["incidents"]:
    if not incident.get("cell_ids"):
        print(json.dumps(incident, indent=2))

print("\nAll incidents grouped by site:")

for incident in data["incidents"]:
    print(
        incident["site_id"],
        incident["cell_ids"],
        incident["start"],
        incident["end"],
        incident["classification"]
    )
