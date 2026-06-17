# Supply Chain Shortest Route Planner

Topic: Dijkstra Algorithm  
Industry: Supply Chain

This project optimizes goods transportation routes between warehouses using a
weighted supply-chain graph and a heap-based Dijkstra algorithm. It calculates
the shortest delivery route by cost, distance, or delivery time, then displays
transportation costs, delivery time, route legs, alternative routes, and delay
risk insights.

## Project Split

- 80% DSA: weighted graph, Dijkstra algorithm, min heap, alternative routes, dynamic rerouting, cost analysis, delivery-time estimation, graph visualization.
- 20% AI: Decision Tree based delay-risk recommendation using historical traffic and weather patterns.

## Run The Dashboard

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

You can also run the frontend directly:

```bash
streamlit run app.py/frontend/streamlit_app_enhanced.py
```

## Run The API

```bash
python api_server.py
```

## Test Core DSA Logic

```bash
python3 -m unittest discover -s tests
```

## Main Modules

- `app.py/backend/supplychain_route_planner/graph.py`: weighted adjacency-list graph.
- `app.py/backend/supplychain_route_planner/dijkstra.py`: heap-based Dijkstra and top-k alternative route search.
- `app.py/backend/supplychain_route_planner/analytics.py`: cost and delivery-time aggregation.
- `app.py/backend/supplychain_route_planner/batch_planner.py`: multiple shipment planning.
- `app.py/backend/supplychain_route_planner/scenario_analysis.py`: blocked-route and budget what-if checks.
- `app.py/backend/supplychain_route_planner/export.py`: CSV and text report export.
- `app.py/backend/supplychain_route_planner/api.py`: FastAPI service.
- `app.py/backend/supplychain_route_planner/recommendation.py`: Decision Tree delay-risk layer.
- `app.py/backend/supplychain_route_planner/visualization.py`: NetworkX route visualization.
- `app.py/frontend/streamlit_app_enhanced.py`: full Streamlit dashboard.
- `streamlit_app.py`: root launcher for the full dashboard.

## Core Features

- Weighted graph of warehouses and transport routes.
- Dijkstra route optimization by minimum cost, minimum distance, or fastest delivery.
- Cost analysis for fuel, toll, transport, warehouse handling, and total route cost.
- Delivery-time output for the full route and every route leg.
- Alternative route ranking using a priority queue.
- Dynamic rerouting by blocking unavailable roads.
- Batch planning for multiple shipments.
- What-if analysis for blockages and budget feasibility.
- CSV/text report export and route-search history.
- Optional AI delay-risk recommendation after the DSA route is calculated.

## Target Users And Scenarios

- Supply chain managers planning daily goods movement between warehouses.
- Logistics coordinators comparing cost, distance, and delivery-time tradeoffs.
- Dispatch teams rerouting shipments when a road or warehouse lane becomes unavailable.
- Operations analysts exporting route reports for review or cost control.
- Students demonstrating Dijkstra on a real industry problem.

Typical scenarios include selecting Mumbai to Delhi and optimizing by cost,
blocking a route such as Mumbai to Pune to simulate disruption, planning several
shipments in one batch, and exporting a cost analysis report for the selected
route.

## Expected Inputs

- Source warehouse and destination warehouse.
- Optimization metric: cost, distance, or time.
- Optional blocked routes for dynamic rerouting.
- Optional budget constraint for feasibility checks.
- Optional batch shipment list with source, destination, metric, and budget.

## Expected Outputs

- Optimized route as an ordered warehouse path.
- Total transportation cost and cost component breakdown.
- Total delivery time and per-leg delivery time.
- Total distance and per-leg distance.
- Ranked alternative routes.
- Supply-chain graph visualization with highlighted selected and blocked routes.
- Exportable route and batch reports.

## Scalability, Usability, And Performance

- Scalability: the graph is stored as an adjacency list, so sparse warehouse
  networks use memory proportional to nodes plus routes, `O(V + E)`.
- Performance: Dijkstra uses `heapq` as a min priority queue with
  `O((V + E) log V)` time complexity for non-negative edge weights.
- Usability: the Streamlit dashboard separates single-route planning, batch
  planning, what-if analysis, and history into focused tabs.
- Maintainability: DSA, analytics, visualization, API, and frontend code are
  separated into modules.
- Enterprise growth path: route data can be loaded from a database or API, and
  the FastAPI layer already exposes programmatic route optimization endpoints.

## How Dijkstra Improves Efficiency

A brute-force route search can require checking many possible paths, which grows
quickly as warehouses and routes increase. Dijkstra avoids exploring every full
path by always expanding the warehouse with the smallest known accumulated
weight. For this product, that means faster route decisions, predictable
performance on large sparse networks, and immediate recalculation when routes
are blocked.

## Deliverables Coverage

- Route optimization module: `dijkstra.py`
- Supply chain graph: `graph.py` and `sample_data.py`
- Cost analysis report: dashboard Cost Analysis tab and `export.py`
- Delivery time output: dashboard metrics, route-leg tables, and API responses
- Product specification: `PRODUCT_SPEC.md`

## Viva Points

- Dijkstra selects the next best warehouse using `heapq` as a min priority queue.
- Supported optimization metrics are cost, distance, and delivery time.
- Time complexity for Dijkstra is `O((V + E) log V)`.
- Dynamic rerouting is handled by excluding blocked edges and running Dijkstra again.
- The AI layer does not replace the DSA engine; it only compares delay risk after routes are calculated.
