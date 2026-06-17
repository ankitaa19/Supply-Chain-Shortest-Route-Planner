"""Network graph visualization helpers."""

from __future__ import annotations

from typing import Iterable

from .graph import WeightedGraph, normalize_route_key


def build_network_figure(
    graph: WeightedGraph,
    selected_route: list[str] | None = None,
    blocked_routes: Iterable[tuple[str, str]] | None = None,
):
    """Build a matplotlib figure with the selected path highlighted."""
    try:
        import matplotlib.pyplot as plt
        import networkx as nx
    except ModuleNotFoundError:  # pragma: no cover - depends on optional UI packages
        return None

    selected_route = selected_route or []
    highlighted = {
        normalize_route_key(source, destination)
        for source, destination in zip(selected_route, selected_route[1:])
    }
    blocked = {
        normalize_route_key(source, destination)
        for source, destination in blocked_routes or []
    }

    network = nx.Graph()
    for source, destination, edge in graph.iter_routes():
        network.add_edge(
            source,
            destination,
            distance=edge.distance_km,
            cost=edge.total_cost,
            time=edge.delivery_time_hr,
        )

    positions = nx.spring_layout(network, seed=7, k=0.85)
    figure, axis = plt.subplots(figsize=(10, 6.5))
    axis.set_axis_off()
    figure.patch.set_facecolor("#f8fafc")
    axis.set_facecolor("#f8fafc")

    edge_colors = []
    edge_widths = []
    edge_styles = []
    for source, destination in network.edges():
        key = normalize_route_key(source, destination)
        if key in blocked:
            edge_colors.append("#dc2626")
            edge_widths.append(2.5)
            edge_styles.append("dashed")
        elif key in highlighted:
            edge_colors.append("#0f766e")
            edge_widths.append(4.0)
            edge_styles.append("solid")
        else:
            edge_colors.append("#94a3b8")
            edge_widths.append(1.6)
            edge_styles.append("solid")

    nx.draw_networkx_nodes(
        network,
        positions,
        ax=axis,
        node_size=1700,
        node_color="#e0f2fe",
        edgecolors="#0369a1",
        linewidths=1.5,
    )
    nx.draw_networkx_labels(
        network,
        positions,
        ax=axis,
        font_size=9,
        font_color="#0f172a",
        font_weight="bold",
    )

    solid_edges = [
        edge for edge, style in zip(network.edges(), edge_styles) if style == "solid"
    ]
    dashed_edges = [
        edge for edge, style in zip(network.edges(), edge_styles) if style == "dashed"
    ]
    _draw_edges(network, positions, axis, solid_edges, edge_colors, edge_widths, "solid")
    _draw_edges(network, positions, axis, dashed_edges, edge_colors, edge_widths, "dashed")

    labels = {
        (source, destination): f"{data['distance']:.0f} km"
        for source, destination, data in network.edges(data=True)
    }
    nx.draw_networkx_edge_labels(
        network,
        positions,
        edge_labels=labels,
        ax=axis,
        font_size=7,
        font_color="#334155",
        rotate=False,
        bbox={"facecolor": "#f8fafc", "edgecolor": "none", "pad": 0.5},
    )
    figure.tight_layout()
    return figure


def _draw_edges(network, positions, axis, edges, all_colors, all_widths, style):
    if not edges:
        return
    edge_list = list(network.edges())
    indices = [edge_list.index(edge) for edge in edges]
    colors = [all_colors[index] for index in indices]
    widths = [all_widths[index] for index in indices]
    import networkx as nx

    nx.draw_networkx_edges(
        network,
        positions,
        edgelist=edges,
        ax=axis,
        edge_color=colors,
        width=widths,
        style=style,
    )
