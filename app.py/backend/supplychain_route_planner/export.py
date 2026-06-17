"""Route export functionality (PDF, CSV)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

from .graph import WeightedGraph


def export_route_to_csv(
    output_path: str,
    source: str,
    destination: str,
    route: list[str],
    report: dict[str, Any],
) -> str:
    """Export route details to CSV format."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with open(output, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)

        # Header
        writer.writerow(["Supply Chain Route Report"])
        writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
        writer.writerow([])

        # Route Summary
        writer.writerow(["Route Summary"])
        writer.writerow(["Source", source])
        writer.writerow(["Destination", destination])
        writer.writerow(["Selected Route", " → ".join(route)])
        writer.writerow([])

        # Metrics
        writer.writerow(["Metrics"])
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Total Distance (km)", f"{report['distance_km']:.2f}"])
        writer.writerow(["Total Delivery Time (hr)", f"{report['delivery_time_hr']:.2f}"])
        writer.writerow(["Total Cost (₹)", f"{report['total_cost']:.2f}"])
        writer.writerow([])

        # Cost Breakdown
        writer.writerow(["Cost Breakdown"])
        writer.writerow(["Component", "Amount (₹)"])
        writer.writerow(["Fuel Cost", f"{report['fuel_cost']:.2f}"])
        writer.writerow(["Toll Cost", f"{report['toll_cost']:.2f}"])
        writer.writerow(["Transportation Cost", f"{report['transportation_cost']:.2f}"])
        writer.writerow(["Warehouse Cost", f"{report['warehouse_cost']:.2f}"])
        writer.writerow(["Total", f"{report['total_cost']:.2f}"])
        writer.writerow([])

        # Route Legs
        writer.writerow(["Route Legs"])
        writer.writerow(
            [
                "From",
                "To",
                "Distance (km)",
                "Time (hr)",
                "Cost (₹)",
                "Traffic",
                "Weather",
            ]
        )

        for leg in report["legs"]:
            writer.writerow(
                [
                    leg["from"],
                    leg["to"],
                    f"{leg['distance_km']:.2f}",
                    f"{leg['delivery_time_hr']:.2f}",
                    f"{leg['total_cost']:.2f}",
                    leg.get("traffic", "N/A"),
                    leg.get("weather", "N/A"),
                ]
            )

    return str(output)


def export_batch_to_csv(
    output_path: str,
    batch_results: list[dict[str, Any]],
) -> str:
    """Export batch planning results to CSV format."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with open(output, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)

        # Header
        writer.writerow(["Batch Route Planning Report"])
        writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
        writer.writerow([])

        # Summary
        writer.writerow(["Summary"])
        writer.writerow(["Shipment", "Source", "Destination", "Route", "Cost (₹)", "Time (hr)", "Status"])

        for result in batch_results:
            route_str = " → ".join(result["route"]) if result["route"] else "N/A"
            writer.writerow(
                [
                    result["shipment_id"],
                    result["source"],
                    result["destination"],
                    route_str,
                    f"{result['total_cost']:.2f}",
                    f"{result['total_time']:.2f}",
                    result["status"],
                ]
            )

        writer.writerow([])
        writer.writerow(["Totals"])
        total_cost = sum(r["total_cost"] for r in batch_results if r["status"] == "success")
        total_time = sum(r["total_time"] for r in batch_results if r["status"] == "success")
        writer.writerow(["Combined Cost (₹)", f"{total_cost:.2f}"])
        writer.writerow(["Combined Time (hr)", f"{total_time:.2f}"])

    return str(output)


def export_comparison_to_csv(
    output_path: str,
    scenarios: list[dict[str, Any]],
) -> str:
    """Export what-if scenario comparisons to CSV format."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with open(output, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)

        # Header
        writer.writerow(["Scenario Comparison Report"])
        writer.writerow([f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
        writer.writerow([])

        # Comparison
        writer.writerow(["Scenario Comparison"])
        writer.writerow(
            [
                "Scenario",
                "Original Route",
                "Alternative Route",
                "Original Cost (₹)",
                "Alternative Cost (₹)",
                "Cost Difference (₹)",
                "Viable",
            ]
        )

        for scenario in scenarios:
            original_route = " → ".join(scenario["original_route"])
            alternative_route = " → ".join(scenario["alternative_route"])
            viable = "Yes" if scenario["is_viable"] else "No"

            writer.writerow(
                [
                    scenario["scenario_name"],
                    original_route,
                    alternative_route,
                    f"{scenario['original_cost']:.2f}",
                    f"{scenario['alternative_cost']:.2f}",
                    f"{scenario['cost_difference']:.2f}",
                    viable,
                ]
            )

    return str(output)


def generate_pdf_summary(
    output_path: str,
    source: str,
    destination: str,
    route: list[str],
    report: dict[str, Any],
) -> str:
    """Generate a text-based PDF-like summary (can be converted to PDF separately)."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    content = f"""
{'='*60}
SUPPLY CHAIN ROUTE OPTIMIZATION REPORT
{'='*60}

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

ROUTE SUMMARY
{'-'*60}
Source Warehouse: {source}
Destination Warehouse: {destination}
Selected Route: {' → '.join(route)}

OPTIMIZATION METRICS
{'-'*60}
Total Distance: {report['distance_km']:.2f} km
Total Delivery Time: {report['delivery_time_hr']:.2f} hours
Total Cost: ₹{report['total_cost']:.2f}

COST BREAKDOWN
{'-'*60}
Fuel Cost:             ₹{report['fuel_cost']:.2f}
Toll Cost:             ₹{report['toll_cost']:.2f}
Transportation Cost:   ₹{report['transportation_cost']:.2f}
Warehouse Cost:        ₹{report['warehouse_cost']:.2f}
{'─'*60}
TOTAL COST:            ₹{report['total_cost']:.2f}

ROUTE LEGS
{'-'*60}
"""

    for i, leg in enumerate(report["legs"], 1):
        content += f"""
Leg {i}: {leg['from']} → {leg['to']}
  Distance: {leg['distance_km']:.2f} km
  Time: {leg['delivery_time_hr']:.2f} hours
  Cost: ₹{leg['total_cost']:.2f}
  Traffic: {leg.get('traffic', 'N/A')}
  Weather: {leg.get('weather', 'N/A')}
"""

    content += f"""
{'='*60}
END OF REPORT
{'='*60}
"""

    with open(output, "w") as f:
        f.write(content)

    return str(output)
