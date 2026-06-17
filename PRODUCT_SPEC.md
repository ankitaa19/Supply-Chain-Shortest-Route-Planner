# Product Specification: Supply Chain Shortest Route Planner

## Problem Statement

Optimize goods transportation routes between warehouses using the Dijkstra
algorithm. The system represents warehouses and roads as a weighted graph,
calculates the shortest delivery route, and reports transportation cost and
delivery-time details.

## Core Features

- Route optimization by minimum total cost, minimum distance, or fastest delivery.
- Weighted graph representation with warehouses as nodes and transport lanes as edges.
- Dijkstra algorithm with a min heap for efficient shortest-path calculation.
- Cost analysis by fuel cost, toll cost, transportation cost, warehouse cost, and total cost.
- Delivery-time output for the complete route and each route leg.
- Supply-chain graph visualization with selected and blocked routes highlighted.
- Alternative route ranking for comparing backup delivery plans.
- Dynamic rerouting by excluding blocked routes and recalculating the shortest path.
- Batch shipment planning for multiple source-destination pairs.
- What-if analysis for route blockages and budget feasibility.
- Route history and search statistics.
- CSV and text export for cost analysis and delivery reports.
- FastAPI service for programmatic route optimization.

## Target Users

- Supply chain managers who need low-cost delivery routes between warehouses.
- Logistics coordinators who compare time, cost, and distance tradeoffs.
- Dispatch operators who need quick rerouting during disruptions.
- Operations analysts who export and review cost reports.
- Students or evaluators reviewing a practical DSA implementation.

## Usage Scenarios

- A manager selects Mumbai as source and Delhi as destination, chooses minimum
  cost, and receives the cheapest route with total cost and delivery time.
- A dispatcher blocks an unavailable road and the system recalculates the best
  alternative route.
- A logistics coordinator plans several shipments in batch mode and exports the
  combined route report.
- An analyst compares route legs to identify which part of a route contributes
  the highest cost or delay risk.
- A developer calls the API endpoint to integrate route optimization with another
  logistics system.

## Inputs

- Source warehouse.
- Destination warehouse.
- Optimization metric: `cost`, `distance`, or `time`.
- Optional blocked routes as source-destination pairs.
- Optional budget value for feasibility checks.
- Optional batch shipment list.

## Outputs

- Optimized route as an ordered list of warehouses.
- Total cost, total distance, and total delivery time.
- Detailed route-leg table with cost, time, distance, traffic, and weather.
- Cost analysis report with fuel, toll, transport, and warehouse cost breakdown.
- Ranked alternative routes.
- Delivery timeline by leg.
- Delay-risk recommendation.
- Exported CSV or text report.

## Scalability Considerations

- The graph uses an adjacency list, which is efficient for sparse supply-chain
  networks where not every warehouse connects to every other warehouse.
- Dijkstra can scale to larger graphs as long as edge weights are non-negative.
- The route engine is separated from the UI, so warehouse data can later be
  loaded from a database, CSV import, or external logistics API.
- The FastAPI layer supports integration with other systems without changing
  the core DSA module.

## Usability Considerations

- The dashboard groups workflows into single-route planning, batch planning,
  what-if analysis, and history.
- Users can switch optimization metrics without changing the warehouse graph.
- Blocked-route controls make dynamic rerouting understandable to non-technical
  users.
- Metrics and tables show both summary and per-leg details so users can audit
  why a route was chosen.
- Exported reports support sharing route decisions outside the application.

## Performance Considerations

- Dijkstra runs in `O((V + E) log V)` time using Python's `heapq` priority queue.
- Memory usage is `O(V + E)` for the adjacency list and route metadata.
- The Streamlit app caches the sample graph and delay predictor to avoid
  rebuilding static objects on every interaction.
- For very large deployments, route calculations can be served through the API
  and backed by persistent storage for graph data and history.

## DSA Efficiency Benefit

The selected DSA concept improves efficiency because Dijkstra avoids brute-force
enumeration of all possible warehouse paths. It always expands the next
warehouse with the lowest known accumulated weight, so the planner quickly finds
the optimal path for cost, distance, or delivery time. This makes route
recalculation practical when roads are blocked or many shipments need to be
planned.

## Deliverables Mapping

| Required Deliverable | Implemented In |
|---|---|
| Route optimization module | `app.py/backend/supplychain_route_planner/dijkstra.py` |
| Supply chain graph | `graph.py` and `sample_data.py` |
| Cost analysis report | `analytics.py`, dashboard Cost Analysis tab, `export.py` |
| Delivery time output | `analytics.py`, dashboard metrics, API responses |

