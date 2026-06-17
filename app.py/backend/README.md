# Backend

This folder contains the DSA and AI logic.

- `supplychain_route_planner/graph.py`: weighted graph model.
- `supplychain_route_planner/dijkstra.py`: min-heap Dijkstra and alternative route search.
- `supplychain_route_planner/analytics.py`: cost and delivery-time calculations.
- `supplychain_route_planner/batch_planner.py`: route planning for multiple shipments.
- `supplychain_route_planner/scenario_analysis.py`: blocked-route and budget what-if analysis.
- `supplychain_route_planner/export.py`: CSV and text report generation.
- `supplychain_route_planner/api.py`: FastAPI route optimization service.
- `supplychain_route_planner/history.py`: persistent route search history.
- `supplychain_route_planner/recommendation.py`: Decision Tree delay-risk recommendation.
- `supplychain_route_planner/sample_data.py`: demo warehouse network.
- `supplychain_route_planner/visualization.py`: graph rendering helper.
