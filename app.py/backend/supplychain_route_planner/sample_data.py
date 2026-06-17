"""Sample warehouse network used by the Streamlit demo."""

from __future__ import annotations

from .graph import WeightedGraph


def load_sample_graph() -> WeightedGraph:
    """Create a realistic Indian supply-chain network."""
    graph = WeightedGraph()
    routes = [
        ("Mumbai", "Pune", 150, 900, 220, 650, 180, 3.0, "High", "Clear"),
        ("Mumbai", "Nashik", 170, 850, 160, 620, 140, 3.5, "Medium", "Clear"),
        ("Mumbai", "Surat", 280, 1350, 330, 900, 200, 5.0, "High", "Rain"),
        ("Pune", "Hyderabad", 560, 2750, 650, 2050, 420, 9.0, "Medium", "Rain"),
        ("Pune", "Nagpur", 710, 3300, 780, 2450, 500, 11.0, "High", "Clear"),
        ("Pune", "Indore", 600, 2900, 700, 2150, 430, 10.0, "Medium", "Clear"),
        ("Nashik", "Indore", 410, 1950, 410, 1550, 300, 7.0, "Low", "Clear"),
        ("Nashik", "Ahmedabad", 470, 2200, 520, 1700, 360, 8.0, "Medium", "Clear"),
        ("Surat", "Ahmedabad", 265, 1200, 260, 950, 210, 4.5, "Low", "Clear"),
        ("Indore", "Delhi", 810, 3800, 900, 3100, 620, 13.0, "Medium", "Fog"),
        ("Ahmedabad", "Delhi", 930, 4300, 1100, 3500, 700, 14.0, "Low", "Clear"),
        ("Nagpur", "Delhi", 1050, 5100, 1250, 4050, 800, 16.0, "Medium", "Fog"),
        ("Hyderabad", "Nagpur", 500, 2350, 550, 1900, 380, 8.0, "Low", "Clear"),
        ("Hyderabad", "Bengaluru", 570, 2700, 600, 2150, 420, 9.5, "Medium", "Clear"),
        ("Bengaluru", "Chennai", 350, 1650, 420, 1350, 280, 6.0, "High", "Rain"),
        ("Chennai", "Hyderabad", 625, 3050, 680, 2350, 450, 10.0, "Medium", "Clear"),
        ("Chennai", "Visakhapatnam", 800, 3900, 850, 3000, 620, 13.0, "Low", "Clear"),
        ("Visakhapatnam", "Kolkata", 880, 4300, 950, 3350, 680, 15.0, "Medium", "Rain"),
        ("Delhi", "Kolkata", 1500, 7200, 1700, 5600, 1100, 24.0, "High", "Fog"),
        ("Nagpur", "Kolkata", 1120, 5400, 1200, 4300, 820, 18.0, "Medium", "Rain"),
    ]

    route_metadata = {
        ("Mumbai", "Pune"): {
            "region": "West",
            "terrain": "Urban",
            "congestion_level": "High",
        },
        ("Mumbai", "Surat"): {
            "region": "West",
            "terrain": "Coastal",
            "congestion_level": "High",
            "infrastructure_quality": "Average",
        },
        ("Pune", "Hyderabad"): {
            "region": "Deccan",
            "terrain": "Industrial",
            "congestion_level": "Medium",
        },
        ("Pune", "Nagpur"): {
            "region": "Central",
            "terrain": "Industrial",
            "congestion_level": "High",
        },
        ("Nashik", "Indore"): {
            "region": "Central",
            "terrain": "Plain",
            "congestion_level": "Low",
        },
        ("Indore", "Delhi"): {
            "region": "North",
            "terrain": "Plain",
            "congestion_level": "Medium",
            "infrastructure_quality": "Average",
        },
        ("Ahmedabad", "Delhi"): {
            "region": "North",
            "terrain": "Plain",
            "congestion_level": "Low",
        },
        ("Nagpur", "Delhi"): {
            "region": "North",
            "terrain": "Plain",
            "congestion_level": "Medium",
            "infrastructure_quality": "Average",
        },
        ("Bengaluru", "Chennai"): {
            "region": "South",
            "terrain": "Urban",
            "congestion_level": "High",
        },
        ("Chennai", "Visakhapatnam"): {
            "region": "South",
            "terrain": "Coastal",
            "congestion_level": "Medium",
            "port_delay_hr": 1.0,
        },
        ("Visakhapatnam", "Kolkata"): {
            "region": "East",
            "terrain": "Coastal",
            "congestion_level": "Medium",
            "infrastructure_quality": "Average",
            "port_delay_hr": 1.5,
        },
        ("Delhi", "Kolkata"): {
            "region": "North",
            "terrain": "Urban",
            "congestion_level": "High",
            "infrastructure_quality": "Average",
        },
        ("Nagpur", "Kolkata"): {
            "region": "East",
            "terrain": "Industrial",
            "congestion_level": "Medium",
            "infrastructure_quality": "Average",
        },
    }

    for (
        source,
        destination,
        distance_km,
        fuel_cost,
        toll_cost,
        transportation_cost,
        warehouse_cost,
        delivery_time_hr,
        traffic,
        weather,
    ) in routes:
        metadata = route_metadata.get((source, destination), {})
        graph.add_route(
            source,
            destination,
            distance_km=distance_km,
            fuel_cost=fuel_cost,
            toll_cost=toll_cost,
            transportation_cost=transportation_cost,
            warehouse_cost=warehouse_cost,
            delivery_time_hr=delivery_time_hr,
            traffic=traffic,
            weather=weather,
            **metadata,
        )

    return graph
