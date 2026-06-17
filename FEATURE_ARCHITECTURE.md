# Supply Chain Route Planner - Feature Architecture

## Project Vision

Optimize transportation routes between warehouses using Dijkstra Algorithm while
supporting route visualization, delivery analysis, cost estimation, batch
planning, and scenario analysis for logistics operations.

## Core DSA Architecture

### Weighted Supply Chain Graph

Status: Complete  
Implementation: `app.py/backend/supplychain_route_planner/graph.py`

- Warehouses are graph nodes.
- Transportation lanes are weighted edges.
- Each edge stores distance, fuel cost, toll cost, transportation cost,
  warehouse handling cost, delivery time, traffic, and weather.
- The graph uses an adjacency-list representation for `O(V + E)` memory.

### Dijkstra Route Optimization Module

Status: Complete  
Implementation: `app.py/backend/supplychain_route_planner/dijkstra.py`

- Finds shortest route by cost, distance, or delivery time.
- Uses `heapq` as a min priority queue.
- Supports blocked-route exclusion for dynamic rerouting.
- Time complexity: `O((V + E) log V)`.
- Returns a `PathResult` containing route, optimized metric, optimized value,
  and full cost/time report.

### Cost And Delivery Analytics

Status: Complete  
Implementation: `app.py/backend/supplychain_route_planner/analytics.py`

- Aggregates distance and delivery time across all route legs.
- Calculates fuel, toll, transportation, warehouse, and total cost.
- Provides display helpers for currency and route formatting.

### Alternative Route Ranking

Status: Complete  
Implementation: `top_k_routes()` in `dijkstra.py`

- Uses a priority queue over simple partial paths.
- Returns ranked route alternatives for comparison and contingency planning.

## Product Features

| Feature | Status | Implementation |
|---|---|---|
| Single route optimization | Complete | `dijkstra.py`, Streamlit dashboard |
| Supply-chain graph visualization | Complete | `visualization.py` |
| Dynamic rerouting | Complete | `blocked_routes` support in `dijkstra.py` |
| Cost analysis report | Complete | `analytics.py`, dashboard, `export.py` |
| Delivery time output | Complete | `analytics.py`, dashboard, API |
| Batch shipment planning | Complete | `batch_planner.py` |
| Budget feasibility check | Complete | `scenario_analysis.py` |
| What-if blockage analysis | Complete | `scenario_analysis.py` |
| Route history and statistics | Complete | `history.py` |
| CSV/text report export | Complete | `export.py` |
| REST API | Complete | `api.py`, `api_server.py` |
| AI delay-risk recommendation | Complete | `recommendation.py` |

## Application Flow

```text
Load sample warehouse data
    -> Build weighted graph
    -> User selects source, destination, metric, and optional constraints
    -> Dijkstra calculates best route
    -> Analytics aggregates cost, distance, and delivery time
    -> UI/API returns route, report, alternatives, and delivery timeline
    -> Optional AI layer compares delay risk
    -> Optional export/history modules persist the result
```

## Frontend

Implementation: `app.py/frontend/streamlit_app_enhanced.py`

- Single Route tab: route inputs, blocked routes, metrics, graph, route legs,
  alternatives, cost analysis, AI delay risk, and export.
- Batch Planning tab: multiple shipment inputs, consolidated cost/time output,
  and batch report export.
- What-if Analysis tab: route blockage and budget feasibility scenarios.
- History & Stats tab: recent route searches and aggregate statistics.

Run through the root launcher:

```bash
streamlit run streamlit_app.py
```

## API

Implementation: `app.py/backend/supplychain_route_planner/api.py`

- `POST /api/optimize-route`
- `POST /api/batch-plan`
- `POST /api/alternatives`
- `POST /api/what-if`
- `GET /api/history`
- `GET /api/statistics`
- `GET /api/nodes`

Run with:

```bash
python api_server.py
```

## Deliverables Mapping

| Required Deliverable | Project Evidence |
|---|---|
| Route optimization module | `dijkstra.py` |
| Supply chain graph | `graph.py`, `sample_data.py`, dashboard graph |
| Cost analysis report | Dashboard Cost Analysis tab, `export.py` |
| Delivery time output | Dashboard summary, route-leg table, API responses |

