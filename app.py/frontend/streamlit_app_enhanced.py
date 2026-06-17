"""Enhanced Streamlit UI for Supply Chain Route Planner with all features."""

from __future__ import annotations

from html import escape
from pathlib import Path
import sys

import streamlit as st

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from supplychain_route_planner.analytics import format_currency, format_route
from supplychain_route_planner.dijkstra import dijkstra, top_k_routes
from supplychain_route_planner.graph import SUPPORTED_SEASONS
from supplychain_route_planner.recommendation import DelayPredictor
from supplychain_route_planner.sample_data import load_sample_graph
from supplychain_route_planner.visualization import build_network_figure
from supplychain_route_planner.batch_planner import batch_plan_routes, ShipmentRequest
from supplychain_route_planner.scenario_analysis import analyze_what_if_blockage, simulate_budget_constraint
from supplychain_route_planner.export import (
    export_route_to_csv,
    export_batch_to_csv,
    generate_pdf_summary,
)
from supplychain_route_planner.history import RouteCache, RouteHistoryStore


METRIC_OPTIONS = {
    "Minimum Cost": "cost",
    "Minimum Distance": "distance",
    "Fastest Delivery": "time",
}


@st.cache_resource
def get_graph():
    return load_sample_graph()


@st.cache_resource
def get_predictor():
    return DelayPredictor()


@st.cache_resource
def get_history_store():
    return RouteHistoryStore()


@st.cache_resource
def get_route_cache():
    return RouteCache()


def main() -> None:
    st.set_page_config(
        page_title="Supply Chain Route Planner",
        page_icon="SC",
        layout="wide",
    )
    _inject_styles()

    graph = get_graph()
    predictor = get_predictor()
    history_store = get_history_store()
    route_cache = get_route_cache()

    # Main navigation
    st.title("AI-Enhanced Supply Chain Route Planner")

    # Top-level tab navigation
    mode_tabs = st.tabs(["Single Route", "Batch Planning", "What-if Analysis", "History & Stats"])

    # ==================== TAB 1: Single Route Optimization ====================
    with mode_tabs[0]:
        single_route_mode(graph, predictor, history_store, route_cache)

    # ==================== TAB 2: Batch Route Planning ====================
    with mode_tabs[1]:
        batch_planning_mode(graph, history_store, route_cache)

    # ==================== TAB 3: What-if Scenario Analysis ====================
    with mode_tabs[2]:
        whatif_analysis_mode(graph)

    # ==================== TAB 4: History & Statistics ====================
    with mode_tabs[3]:
        history_stats_mode(history_store)


def single_route_mode(graph, predictor, history_store, route_cache):
    """Single route optimization interface."""
    st.header("Single Route Optimization")

    with st.sidebar:
        st.subheader("Route Configuration")
        nodes = graph.nodes

        col1, col2 = st.columns(2)
        with col1:
            source = st.selectbox("Source", nodes, index=nodes.index("Mumbai"), key="src_single")
        with col2:
            destination = st.selectbox("Destination", nodes, index=nodes.index("Delhi"), key="dst_single")

        metric_label = st.radio("Optimize By", list(METRIC_OPTIONS), horizontal=True)
        metric = METRIC_OPTIONS[metric_label]

        st.divider()
        st.subheader("Constraints")

        # Budget constraint
        use_budget = st.checkbox("Apply Budget Constraint", value=False)
        budget = None
        if use_budget:
            budget = st.number_input("Max Budget (₹)", min_value=0, value=5000, step=100)

        # Route blockages
        route_label_map = _route_label_map(graph)
        blocked_labels = st.multiselect(
            "Block Routes",
            options=list(route_label_map),
            help="Select roads that are unavailable",
        )
        blocked_routes = [route_label_map[label] for label in blocked_labels]

        st.divider()
        route_context = _route_context_controls("single")

        # Dynamic rerouting info
        if blocked_labels:
            st.info("Dynamic rerouting enabled - system will find alternative routes")

    # Validation
    if source == destination:
        st.error("Source and destination must be different")
        return

    try:
        conditioned_graph = _conditioned_graph(graph, route_context)

        # Apply budget constraint if enabled
        if use_budget and budget:
            budget_result = simulate_budget_constraint(
                graph,
                source,
                destination,
                budget,
                metric,
                **route_context,
            )
            if not budget_result["feasible"]:
                st.warning(budget_result["message"])
                st.info(f"Best route costs ₹{budget_result['cost']:.0f}")

        # Get best route
        best_route = route_cache.get_or_compute(
            conditioned_graph,
            source,
            destination,
            metric,
            blocked_routes,
            lambda: dijkstra(
                conditioned_graph,
                source,
                destination,
                metric=metric,
                blocked_routes=blocked_routes,
            ),
            constraints=route_context,
        )

        # Get alternatives
        alternatives = top_k_routes(
            conditioned_graph,
            source,
            destination,
            metric=metric,
            k=5,
            blocked_routes=blocked_routes,
        )

        _record_history_once(
            history_store,
            "single_route_history_key",
            source=source,
            destination=destination,
            route=best_route.route,
            metric=metric,
            total_cost=best_route.report["total_cost"],
            delivery_time_hr=best_route.report["delivery_time_hr"],
            distance_km=best_route.report["distance_km"],
            budget_used=budget,
            blocked_routes=blocked_routes,
            note=_route_context_note(route_context),
        )

    except ValueError as exc:
        st.error(str(exc))
        return

    # Display summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Cost", f"₹{best_route.report['total_cost']:.0f}")
    with col2:
        st.metric("Distance", f"{best_route.report['distance_km']:.0f} km")
    with col3:
        st.metric("Delivery Time", f"{best_route.report['delivery_time_hr']:.1f} hr")
    with col4:
        if use_budget and budget:
            remaining = budget - best_route.report["total_cost"]
            st.metric("Budget Remaining", f"₹{remaining:.0f}", delta=f"{(remaining/budget)*100:.0f}%")
        else:
            st.metric("Route Risk", f"{best_route.report['route_risk'] * 100:.0f}%")

    st.divider()

    # Tabs for detailed information
    route_tab, alternatives_tab, cost_tab, ai_tab, export_tab = st.tabs(
        ["Route Map", "Alternatives", "Cost Analysis", "🤖 AI Insights", "Export"]
    )

    # Route Map Tab
    with route_tab:
        col_map, col_details = st.columns([1.2, 0.8])

        with col_map:
            st.subheader("Warehouse Network")
            figure = build_network_figure(
                conditioned_graph,
                selected_route=best_route.route,
                blocked_routes=blocked_routes,
            )
            if figure is None:
                st.info("Install networkx to render the route graph")
            else:
                st.pyplot(figure, clear_figure=True)

        with col_details:
            st.subheader("Selected Route")
            route_text = format_route(best_route.route)
            st.markdown(f"<div class='route-path'>{route_text}</div>", unsafe_allow_html=True)

            st.subheader("Route Legs")
            _render_leg_table(best_route.report["legs"])

            if blocked_labels:
                st.success("Dynamic rerouting applied")

    # Alternatives Tab
    with alternatives_tab:
        st.subheader("Top 5 Alternative Routes")
        alt_data = _alternative_rows(alternatives)
        st.dataframe(alt_data, width="stretch", hide_index=True)

    # Cost Analysis Tab
    with cost_tab:
        st.subheader("Detailed Cost Breakdown")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Fuel Cost", f"₹{best_route.report['fuel_cost']:.0f}")
        with col2:
            st.metric("Toll Cost", f"₹{best_route.report['toll_cost']:.0f}")
        with col3:
            st.metric("Transport", f"₹{best_route.report['transportation_cost']:.0f}")
        with col4:
            st.metric("Warehouse", f"₹{best_route.report['warehouse_cost']:.0f}")

        st.subheader("Delivery Timeline")
        _render_delivery_breakdown(best_route.report["legs"])

    # AI Insights Tab
    with ai_tab:
        st.subheader("🤖 Delay Risk Analysis")
        recommendation = predictor.recommend(
            conditioned_graph,
            selected_route=best_route.route,
            alternatives=[route.route for route in alternatives],
        )

        col1, col2 = st.columns(2)

        with col1:
            st.markdown(f"**Selected Route:** {format_route(best_route.route)}")
            risk_pct = recommendation.selected_risk * 100
            st.metric("Delay Risk", f"{risk_pct:.0f}%")

        with col2:
            st.markdown(f"**Recommended Route:** {format_route(recommendation.recommended_route)}")
            risk_pct = recommendation.recommended_risk * 100
            st.metric("Delay Risk", f"{risk_pct:.0f}%")

        _render_ai_recommendation(recommendation)

        st.subheader("Risk by Leg")
        risk_data = _risk_rows(conditioned_graph, best_route.route, predictor)
        st.dataframe(risk_data, width="stretch", hide_index=True)

    # Export Tab
    with export_tab:
        st.subheader("Export Route Report")

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("Export as CSV", key="export_csv"):
                csv_path = export_route_to_csv(
                    f"export_{source}_{destination}.csv",
                    source,
                    destination,
                    best_route.route,
                    best_route.report,
                )
                st.success(f"Exported to {csv_path}")

        with col2:
            if st.button("Export as Text", key="export_txt"):
                txt_path = generate_pdf_summary(
                    f"export_{source}_{destination}.txt",
                    source,
                    destination,
                    best_route.route,
                    best_route.report,
                )
                st.success(f"Exported to {txt_path}")

        with col3:
            st.info("Files are saved to the project directory")


def batch_planning_mode(graph, history_store, route_cache):
    """Batch shipment planning interface."""
    st.header("Batch Route Planning")

    st.info("Plan routes for multiple shipments simultaneously")

    nodes = list(graph.nodes)
    metric_options = {v: k for k, v in METRIC_OPTIONS.items()}

    col1, col2 = st.columns([2, 1])

    with col1:
        num_shipments = st.number_input("Number of Shipments", min_value=1, max_value=10, value=3)

    with col2:
        default_metric = st.selectbox("Default Metric", list(METRIC_OPTIONS.keys()))

    route_context = _route_context_controls("batch")
    shipments_data = []

    # Input shipment details
    st.subheader("Shipment Details")
    for i in range(num_shipments):
        with st.expander(f"Shipment #{i+1}", expanded=i == 0):
            col1, col2, col3 = st.columns(3)

            with col1:
                src = st.selectbox(f"Source {i+1}", nodes, key=f"batch_src_{i}")
            with col2:
                dst = st.selectbox(f"Destination {i+1}", nodes, key=f"batch_dst_{i}")
            with col3:
                budget = st.number_input(f"Budget {i+1} (₹)", min_value=0, value=0, step=100, key=f"batch_budget_{i}")

            shipments_data.append(
                {
                    "shipment_id": f"S{i+1}",
                    "source": src,
                    "destination": dst,
                    "metric": METRIC_OPTIONS[default_metric],
                    "budget": budget if budget > 0 else None,
                }
            )

    # Process batch
    if st.button("Optimize All Routes", type="primary"):
        st.subheader("Batch Results")

        # Create shipment requests
        requests = [
            ShipmentRequest(
                shipment_id=s["shipment_id"],
                source=s["source"],
                destination=s["destination"],
                metric=s["metric"],
                budget=s["budget"],
                **route_context,
            )
            for s in shipments_data
        ]

        # Process batch
        results = batch_plan_routes(graph, requests, route_cache=route_cache)

        # Display results
        result_data = []
        export_rows = []
        for r in results:
            result_data.append(
                {
                    "Shipment": r.shipment_id,
                    "Source": r.source,
                    "Destination": r.destination,
                    "Route": " → ".join(r.route) if r.route else "N/A",
                    "Cost (₹)": f"{r.total_cost:.0f}",
                    "Time (hr)": f"{r.total_time:.1f}",
                    "Distance (km)": f"{r.total_distance:.0f}",
                    "Status": r.status,
                }
            )
            export_rows.append(
                {
                    "shipment_id": r.shipment_id,
                    "source": r.source,
                    "destination": r.destination,
                    "route": r.route,
                    "total_cost": r.total_cost,
                    "total_time": r.total_time,
                    "status": r.status,
                }
            )

        st.dataframe(result_data, width="stretch", hide_index=True)

        # Summary statistics
        col1, col2, col3 = st.columns(3)
        successful = [r for r in results if r.status == "success"]

        with col1:
            st.metric("Successful", len(successful))
        with col2:
            total_cost = sum(r.total_cost for r in successful)
            st.metric("Total Cost", f"₹{total_cost:.0f}")
        with col3:
            total_time = sum(r.total_time for r in successful)
            st.metric("Total Time", f"{total_time:.1f} hr")

        csv_path = export_batch_to_csv("batch_results.csv", export_rows)
        st.success(f"Batch report exported to {csv_path}")

        # Store in history
        for r in results:
            history_store.add_entry(
                source=r.source,
                destination=r.destination,
                route=r.route,
                metric=r.optimized_metric,
                total_cost=r.total_cost,
                delivery_time_hr=r.total_time,
                distance_km=r.total_distance,
                status=r.status,
            )


def whatif_analysis_mode(graph):
    """What-if scenario analysis interface."""
    st.header("What-if Scenario Analysis")

    st.info("Analyze the impact of route blockages and budget constraints")

    with st.sidebar:
        st.subheader("Scenario Setup")
        nodes = graph.nodes

        scenario_type = st.radio("Analysis Type", ["Route Blockage", "Budget Constraint"], horizontal=True)
        route_context = _route_context_controls("whatif")

    if scenario_type == "Route Blockage":
        col1, col2 = st.columns(2)
        with col1:
            source = st.selectbox("Source", nodes, index=nodes.index("Mumbai"))
        with col2:
            destination = st.selectbox("Destination", nodes, index=nodes.index("Delhi"))

        metric = st.radio("Metric", list(METRIC_OPTIONS.keys()), horizontal=True)

        # Route blockage selection
        route_label_map = _route_label_map(graph)
        blocked_labels = st.multiselect(
            "Routes to Block",
            options=list(route_label_map),
            help="Select routes to simulate blockage",
        )
        blocked_routes = [route_label_map[label] for label in blocked_labels]

        if not blocked_routes:
            st.warning("Select at least one route to block")
        else:
            if st.button("Analyze Scenario", type="primary"):
                result = analyze_what_if_blockage(
                    graph,
                    source,
                    destination,
                    blocked_routes,
                    metric=METRIC_OPTIONS[metric],
                    **route_context,
                )

                # Display comparison
                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("Original Route")
                    st.markdown(f"**Route:** {format_route(result.original_route)}")
                    st.metric("Cost", f"₹{result.original_cost:.0f}")
                    st.metric("Time", f"{result.original_time:.1f} hr")

                with col2:
                    st.subheader("Alternative Route")
                    st.markdown(f"**Route:** {format_route(result.alternative_route)}")
                    st.metric("Cost", f"₹{result.alternative_cost:.0f}", delta=f"₹{result.cost_difference:.0f}")
                    st.metric("Time", f"{result.alternative_time:.1f} hr", delta=f"{result.time_difference:.1f} hr")

                st.divider()
                st.markdown(f"**Outcome:** {result.message}")

                if result.is_viable:
                    st.success("Alternative route is viable")
                else:
                    st.error("No viable alternative found")

    else:  # Budget Constraint
        col1, col2 = st.columns(2)
        with col1:
            source = st.selectbox("Source", nodes, index=nodes.index("Mumbai"), key="budget_src")
        with col2:
            destination = st.selectbox("Destination", nodes, index=nodes.index("Delhi"), key="budget_dst")

        metric = st.radio("Metric", list(METRIC_OPTIONS.keys()), horizontal=True)
        budget = st.number_input("Budget Limit (₹)", min_value=0, value=5000, step=100)

        if st.button("Check Budget Feasibility", type="primary"):
            result = simulate_budget_constraint(
                graph,
                source,
                destination,
                budget,
                metric=METRIC_OPTIONS[metric],
                **route_context,
            )

            if result["feasible"]:
                st.success("Route found within budget")
                st.metric("Cost", f"₹{result['cost']:.0f}")
                st.metric("Budget Remaining", f"₹{result['remaining']:.0f}")
            else:
                st.error("No route found within budget")
                st.metric("Minimum Cost", f"₹{result['cost']:.0f}")
                st.metric("Over Budget", f"₹{result['excess']:.0f}")

            st.divider()
            st.markdown(f"**Message:** {result['message']}")


def history_stats_mode(history_store):
    """History and statistics interface."""
    st.header("History & Statistics")

    tabs = st.tabs(["Recent Searches", "Statistics"])

    with tabs[0]:
        st.subheader("Recent Route Searches")

        limit = st.slider("Show last N searches", min_value=5, max_value=50, value=10)
        recent = history_store.get_recent(limit)

        if recent:
            history_data = []
            for h in recent:
                history_data.append(
                    {
                        "Time": h.timestamp.split("T")[1][:8],
                        "Source": h.source,
                        "Destination": h.destination,
                        "Route": " → ".join(h.route),
                        "Metric": h.metric,
                        "Cost (₹)": f"{h.total_cost:.0f}",
                        "Time (hr)": f"{h.delivery_time_hr:.1f}",
                        "Status": h.status,
                    }
                )

            st.dataframe(history_data, width="stretch", hide_index=True)
        else:
            st.info("No search history yet")

    with tabs[1]:
        st.subheader("Search Statistics")

        stats = history_store.get_statistics()

        if stats["total_searches"] > 0:
            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric("Total Searches", stats["total_searches"])
            with col2:
                st.metric("Average Cost", f"₹{stats['avg_cost']:.0f}")
            with col3:
                st.metric("Average Time", f"{stats['avg_time']:.1f} hr")

            st.divider()
            st.subheader("Searches by Optimization Metric")
            metric_stats = stats["total_searches_by_metric"]
            st.bar_chart(metric_stats)

            st.subheader("Most Used Source")
            st.metric("Frequent Warehouse", stats["most_common_source"] or "N/A")
        else:
            st.info("No statistics available yet")


# ==================== HELPER FUNCTIONS ====================


def _render_ai_recommendation(recommendation) -> None:
    selected_risk = f"{recommendation.selected_risk * 100:.0f}%"
    recommended_risk = f"{recommendation.recommended_risk * 100:.0f}%"

    if recommendation.recommended_route != recommendation.selected_route:
        message = (
            f"{recommendation.message} The recommended route has lower predicted "
            f"delay risk ({recommended_risk} vs {selected_risk})."
        )
        modifier = "recommendation-panel--warning"
    else:
        message = (
            f"{recommendation.message} The selected route remains the best option "
            f"for delay risk ({selected_risk})."
        )
        modifier = "recommendation-panel--success"

    st.markdown(
        f"""
        <div class="recommendation-panel {modifier}">
            <strong>Recommendation:</strong> {escape(message)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_leg_table(legs: list[dict]) -> None:
    rows = [
        {
            "From → To": f"{leg['from']} → {leg['to']}",
            "Distance (km)": f"{leg['distance_km']:.0f}",
            "Time (hr)": f"{leg['delivery_time_hr']:.1f}",
            "Cost (₹)": f"{leg['total_cost']:.0f}",
            "Traffic": leg["traffic"],
            "Weather": leg["weather"],
            "Risk": f"{leg['risk_probability'] * 100:.0f}%",
            "Region": leg["region"],
            "Adjustments": ", ".join(leg["adjustment_notes"]) or "None",
        }
        for leg in legs
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _alternative_rows(routes) -> list[dict]:
    rows = []
    for index, route in enumerate(routes, start=1):
        rows.append(
            {
                "Rank": index,
                "Route": format_route(route.route),
                "Cost (₹)": f"{route.report['total_cost']:.0f}",
                "Time (hr)": f"{route.report['delivery_time_hr']:.1f}",
                "Distance (km)": f"{route.report['distance_km']:.0f}",
            }
        )
    return rows


def _render_delivery_breakdown(legs: list[dict]) -> None:
    rows = [
            {
                "Leg": f"{leg['from']} → {leg['to']}",
                "Duration (hr)": f"{leg['delivery_time_hr']:.1f}",
                "Clearance Delay (hr)": f"{leg['clearance_delay_hr']:.1f}",
            }
        for leg in legs
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _risk_rows(graph, route: list[str], predictor: DelayPredictor) -> list[dict]:
    rows = []
    for source, destination in zip(route, route[1:]):
        edge = graph.get_edge(source, destination)
        prediction = predictor.predict_edge(edge)
        rows.append(
            {
                "Leg": f"{source} → {destination}",
                "Traffic": edge.traffic,
                "Weather": edge.weather,
                "Risk": prediction.label,
                "Probability": f"{prediction.probability * 100:.0f}%",
                "Region": edge.region,
            }
        )
    return rows


def _route_context_controls(key_prefix: str) -> dict:
    season = st.selectbox(
        "Season",
        list(SUPPORTED_SEASONS),
        index=list(SUPPORTED_SEASONS).index("Summer"),
        key=f"{key_prefix}_season",
    )
    apply_clearance_delays = st.checkbox(
        "Apply Customs / Port Delays",
        value=False,
        key=f"{key_prefix}_clearance",
    )
    apply_region_delays = st.checkbox(
        "Apply Region Delay Rules",
        value=False,
        key=f"{key_prefix}_region",
    )
    return {
        "season": season,
        "apply_clearance_delays": apply_clearance_delays,
        "apply_region_delays": apply_region_delays,
    }


def _conditioned_graph(graph, route_context: dict):
    return graph.with_route_conditions(**route_context)


def _route_context_note(route_context: dict) -> str:
    enabled = [route_context["season"]]
    if route_context["apply_clearance_delays"]:
        enabled.append("customs/port delays")
    if route_context["apply_region_delays"]:
        enabled.append("region rules")
    return "Conditions: " + ", ".join(enabled)


def _route_label_map(graph) -> dict[str, tuple[str, str]]:
    labels = {}
    for source, destination, _edge in sorted(graph.iter_routes()):
        labels[f"{source} → {destination}"] = (source, destination)
    return labels


def _record_history_once(history_store, state_key: str, **entry) -> None:
    route_signature = (
        entry["source"],
        entry["destination"],
        tuple(entry["route"]),
        entry["metric"],
        entry.get("budget_used"),
        tuple(tuple(route) for route in entry.pop("blocked_routes", [])),
        entry.get("note", ""),
        entry.get("status", "success"),
    )
    if st.session_state.get(state_key) == route_signature:
        return

    history_store.add_entry(**entry)
    st.session_state[state_key] = route_signature


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 2rem;
        }
        .route-path {
            border-left: 4px solid var(--primary-color, #ff4b4b);
            background: var(--secondary-background-color, #f8fafc);
            padding: 0.85rem 1rem;
            margin: 0.25rem 0 1rem 0;
            font-weight: 700;
            color: var(--text-color, #0f172a);
            line-height: 1.6;
            border-radius: 4px;
        }
        .recommendation-panel {
            background: var(--secondary-background-color, #f8fafc);
            border: 1px solid rgba(128, 128, 128, 0.35);
            border-left: 4px solid var(--primary-color, #ff4b4b);
            border-radius: 8px;
            color: var(--text-color, #0f172a);
            font-weight: 500;
            line-height: 1.6;
            margin: 1rem 0 1.5rem 0;
            padding: 0.9rem 1rem;
        }
        .recommendation-panel strong {
            color: var(--text-color, #0f172a);
        }
        .recommendation-panel--success {
            border-left-color: #16a34a;
        }
        .recommendation-panel--warning {
            border-left-color: #d97706;
        }
        [data-testid="stMetric"] {
            background: var(--secondary-background-color, #ffffff);
            border: 1px solid rgba(128, 128, 128, 0.35);
            padding: 0.7rem 0.85rem;
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
            color: var(--text-color, #0f172a);
        }
        [data-testid="stMetric"] * {
            color: var(--text-color, #0f172a) !important;
        }
        [data-testid="stMetricLabel"] {
            opacity: 0.82;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
