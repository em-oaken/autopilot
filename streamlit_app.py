import math
import pandas as pd
import streamlit as st
import altair as alt
from shapely.geometry import Point

from app.experiment import Experiment

st.set_page_config(page_title="Autopilot Experiment", layout="wide")

st.title("Autopilot: Track Experiment")
st.markdown("Run simple generations, visualize the best route, and export.")

# Sidebar controls
with st.sidebar:
    st.header("Settings")
    n_objects = st.number_input("Number of objects", min_value=3, max_value=100, value=10, step=1)
    ngen = st.number_input("Generations to run", min_value=1, max_value=1000, value=10, step=1)
    dt = st.number_input("Time step (seconds)", min_value=0.001, max_value=1.0, value=0.01, step=0.001, format="%.3f")
    pick_top_percent = st.slider("Top % selection", min_value=0.05, max_value=0.9, value=0.2, step=0.05)
    track_options = ["default", "left turn", "left then right turn", "right turn"]
    track_name = st.selectbox("Track", options=track_options, index=0)
    run_btn = st.button("Run Simulation")

    st.divider()

    export_base = st.text_input("Export base name", value="best_routes_generated")
    export_btn = st.button("Export Best Routes Excel")

# Initialize session state
if "exp" not in st.session_state:
    st.session_state.exp = None
if "overlays" not in st.session_state:
    # List of dicts: {label: str, df: pd.DataFrame with columns x,y}
    st.session_state.overlays = []

col_msg, col_chart = st.columns([1, 2])

if run_btn:
    exp = Experiment(n_objects=int(n_objects), dt=float(dt), pick_top_percent=float(pick_top_percent), track_name=str(track_name))
    st.session_state.exp = exp

    # Run ngen lightweight generations (without calling orchestrate to keep UI responsive)
    for _ in range(int(ngen)):
        exp.setup_nextgen()
        exp.simulate()
        exp.learn()

# If we have an experiment with results, render summary and chart regardless of button state
exp = st.session_state.get("exp")
if exp is not None and getattr(exp, "latest_gen_df", None) is not None and not exp.latest_gen_df.empty:
    # Build all-generations DataFrame from Experiment's records
    all_df = pd.DataFrame(getattr(exp, "all_gens_df", []) or [], columns=getattr(exp, "record_cols", []))
    latest_df = exp.latest_gen_df
    with col_msg:
        st.subheader("Generations summary")

        # Compute per-generation aggregates across all results
        all_df = all_df.copy()
        # Compute number of points for each object/row
        all_df["n_points"] = all_df["object"].apply(lambda o: len(getattr(o, "position_h", []) or []))

        agg = (
            all_df.groupby("gen")
            .agg(
                avg_points=("n_points", "mean"),
                median_score=("score", "median"),
                max_score=("score", "max"),
            )
            .reset_index()
            .sort_values("gen")
        )
        # Nicely formatted table
        agg["avg_points"] = agg["avg_points"].round(2)
        agg["median_score"] = agg["median_score"].round(3)
        agg["max_score"] = agg["max_score"].round(3)
        st.dataframe(agg, use_container_width=True)

        st.subheader("Lineage (branch graph)")

        # Nodes: every (gen, id). Edges: parent->child across generations from exp.lineage_edges
        nodes_df_base = (
            all_df[["gen", "id"]]
            .drop_duplicates()
            .assign(series=lambda d: d["id"].astype(int).apply(lambda i: f"ID {i}"))
        )

        # Compute an ordering of objects (Y-axis) to improve readability:
        # - primary: first generation seen (ascending)
        # - secondary: persistence length (number of gens, descending)
        # - tertiary: id (ascending)
        per_id = (
            all_df.groupby("id")
            .agg(first_gen=("gen", "min"), gens=("gen", "nunique"))
            .reset_index()
        )
        series_order = (
            per_id.sort_values(["first_gen", "gens", "id"], ascending=[True, False, True])["id"]
            .astype(int)
            .apply(lambda i: f"ID {i}")
            .tolist()
        )

        # Build lineage graphs
        lineage = getattr(exp, "lineage_edges", []) or []
        children_by_parent = {}
        outgoing_sources = set()
        for (src_gen, src_id, dst_gen, dst_id) in lineage:
            children_by_parent.setdefault((int(src_gen), int(src_id)), []).append((int(dst_gen), int(dst_id)))
            outgoing_sources.add((int(src_gen), int(src_id)))

        # Determine which children to suppress: if parent has multiple children and
        # none of those children have outgoing edges, keep only one (best-score child)
        # and mark it with a special marker.
        score_map = (
            all_df.set_index(["gen", "id"])["score"].to_dict()
        )
        suppressed_children = set()
        marked_children = set()
        child_sources = { (int(src_gen), int(src_id)) for (src_gen, src_id, _, _) in lineage }
        have_outgoing = { (int(src_gen), int(src_id)) for (src_gen, src_id, _, _) in lineage }
        child_has_outgoing = { (int(dst_gen), int(dst_id)) for (_, _, dst_gen, dst_id) in lineage }

        for parent, kids in children_by_parent.items():
            if len(kids) <= 1:
                continue
            # Check if any kid has outgoing edges (appears as a source)
            if any(k in have_outgoing for k in kids):
                continue  # keep all, since branching continues
            # All kids are terminal: select one to keep (best score), suppress others
            def kid_score(k):
                return score_map.get((k[0], k[1]), float('-inf'))
            keep = max(kids, key=kid_score)
            marked_children.add(keep)
            for k in kids:
                if k != keep:
                    suppressed_children.add(k)

        # Build edge rows after suppression and collect allowed node pairs
        allowed_nodes = set()
        edge_rows = []
        for (src_gen, src_id, dst_gen, dst_id) in lineage:
            if (int(dst_gen), int(dst_id)) in suppressed_children:
                continue
            edge_id = f"{src_gen}:{src_id}->{dst_gen}:{dst_id}"
            edge_rows.append({"gen": int(src_gen), "series": f"ID {int(src_id)}", "edge": edge_id})
            edge_rows.append({"gen": int(dst_gen), "series": f"ID {int(dst_id)}", "edge": edge_id})
            allowed_nodes.add((int(src_gen), int(src_id)))
            allowed_nodes.add((int(dst_gen), int(dst_id)))

        # Filter nodes to remove suppressed children so they don't appear as orphan points
        if suppressed_children:
            sup_df = pd.DataFrame(list(suppressed_children), columns=["gen", "id"])
            nodes_df = (
                nodes_df_base.merge(sup_df.assign(_drop=1), on=["gen", "id"], how="left")
                .query("_drop.isna()")
                .drop(columns=["_drop"])  # keep only non-suppressed
            )
        else:
            nodes_df = nodes_df_base

        # Remove nodes that have neither parent nor children (i.e., not part of any edge)
        if allowed_nodes:
            allow_df = pd.DataFrame(list(allowed_nodes), columns=["gen", "id"]).assign(_keep=1)
            nodes_df = (
                nodes_df.merge(allow_df, on=["gen", "id"], how="inner")
                .drop(columns=["_keep"])  # keep only nodes that participate in lineage edges
            )

        if edge_rows or not nodes_df.empty:
            # Height scales with number of unique IDs for readability
            # Limit order to the series present after filtering
            present_series = nodes_df["series"].unique().tolist()
            unique_series = [s for s in (series_order or present_series) if s in present_series]
            # Reduce vertical spacing between objects by lowering per-series step
            line_height = max(220, 8 * len(unique_series) + 10)

            layers = []
            if edge_rows:
                edges_long = pd.DataFrame(edge_rows)
                lines = (
                    alt.Chart(edges_long)
                    .mark_line(strokeWidth=0.5)
                    .encode(
                        x=alt.X("gen:Q", title="Generation"),
                        y=alt.Y("series:N", title="Object", sort=unique_series),
                        detail="edge:N",
                        color=alt.value("#999"),
                        opacity=alt.value(0.9),
                    )
                )
                layers.append(lines)

            # Draw nodes on top
            nodes = (
                alt.Chart(nodes_df)
                .mark_point(size=60, filled=True)
                .encode(
                    x=alt.X("gen:Q", title="Generation"),
                    y=alt.Y("series:N", title="Object", sort=unique_series),
                    color=alt.value("#333"),
                )
            )
            layers.append(nodes)

            # Special markers for the chosen representative child among suppressed siblings
            if marked_children:
                mark_df = pd.DataFrame(
                    [(g, i, f"ID {int(i)}") for (g, i) in marked_children],
                    columns=["gen", "id", "series"]
                )
                markers = (
                    alt.Chart(mark_df)
                    .mark_point(size=140, shape='triangle-up', filled=True, color='#d62728')
                    .encode(
                        x=alt.X("gen:Q"),
                        y=alt.Y("series:N", sort=unique_series),
                    )
                )
                layers.append(markers)

            # Highlight best-score node per generation with a larger green marker
            try:
                best_idx = all_df.groupby("gen")["score"].idxmax()
                best_pairs = (
                    all_df.loc[best_idx, ["gen", "id"]]
                    .astype({"gen": int, "id": int})
                    .drop_duplicates()
                )
                present_pairs = nodes_df[["gen", "id"]].astype({"gen": int, "id": int}).drop_duplicates()
                best_present = best_pairs.merge(present_pairs, on=["gen", "id"], how="inner")
                if not best_present.empty:
                    best_present = best_present.assign(series=best_present["id"].apply(lambda i: f"ID {int(i)}"))
                    best_layer = (
                        alt.Chart(best_present)
                        .mark_point(size=240, filled=True, color="#2ca02c")
                        .encode(
                            x=alt.X("gen:Q"),
                            y=alt.Y("series:N", sort=unique_series),
                        )
                    )
                    layers.append(best_layer)
            except Exception:
                pass

            st.altair_chart(alt.layer(*layers).properties(height=line_height), use_container_width=True)
        else:
            st.info("Run at least two generations to view lineages.")

    # Extract current best route
    best_idx = latest_df["score"].idxmax()
    best_obj = latest_df.loc[best_idx, "object"]
    route_points = [{"x": pt.x, "y": pt.y} for pt in getattr(best_obj, "position_h", [])]
    current_route_df = pd.DataFrame(route_points)

    # Track line from experiment's current track geometry
    try:
        coords = list(getattr(exp.track.track, "coords"))
    except Exception:
        coords = None
    if not coords:
        geom = getattr(exp.track, "track", None)
        L = getattr(geom, "length", 0.0) if geom is not None else 0.0
        coords = []
        if L and L > 0:
            n = 200
            for i in range(n + 1):
                p = geom.interpolate(L * i / n)
                coords.append((p.x, p.y))
        else:
            coords = [(0.0, 0.0)]
    track_df = pd.DataFrame({"x": [c[0] for c in coords], "y": [c[1] for c in coords]})

    with col_chart:
        st.subheader("Select routes to display")

        objects_for_selection = (
            all_df
            .sort_values(['gen', 'score'], ascending=[False, False])
            .reset_index(drop=True)
        )

        # Build option labels mapping to object IDs
        options = []
        label_to_id = {}
        for _, row in objects_for_selection.iterrows():
            lbl = f"ID {int(row['id'])}/g{int(row['gen'])} score {float(row['score']):.2f}"
            options.append(lbl)
            label_to_id[lbl] = int(row["id"])

        default_labels = options[:1]  # preselect best single route
        sel_labels = st.multiselect("Computed routes to display", options=options, default=default_labels)
        show_track = st.checkbox("Show track", value=True)

        # Build combined dataframe: include optional Track and each selected route
        series_frames = []
        if show_track:
            series_frames.append(track_df.assign(series="Track")["x y series".split()])

        for sel_lbl in sel_labels:
            obj_id = label_to_id.get(sel_lbl)
            obj_row = objects_for_selection[objects_for_selection["id"] == obj_id].iloc[0]
            obj = obj_row["object"]
            pts = [{"x": pt.x, "y": pt.y} for pt in getattr(obj, "position_h", [])]

            df_i = pd.DataFrame(pts)
            if not df_i.empty:
                series_frames.append(df_i.assign(series=f"{sel_lbl}")["x y series".split()])

        if series_frames:
            combined_df = pd.concat(series_frames, ignore_index=True)

            # Enforce equal scaling: set axis domains and width based on data ranges
            try:
                x_min = float(combined_df["x"].min())
                x_max = float(combined_df["x"].max())
                y_min = float(combined_df["y"].min())
                y_max = float(combined_df["y"].max())
                x_range = max(1e-6, x_max - x_min)
                y_range = max(1e-6, y_max - y_min)
                pad_x = 0.05 * x_range
                pad_y = 0.05 * y_range
                x_domain = [x_min - pad_x, x_max + pad_x]
                y_domain = [y_min - pad_y, y_max + pad_y]
                base_height = 420
                width = int(base_height * (x_range / y_range))
                width = max(320, min(width, 1200))
            except Exception:
                x_domain = None
                y_domain = None
                base_height = 420
                width = 600

            chart = (
                alt.Chart(combined_df)
                .mark_line()
                .encode(
                    x=alt.X("x:Q", title="x", scale=alt.Scale(domain=x_domain)),
                    y=alt.Y("y:Q", title="y", scale=alt.Scale(domain=y_domain)),
                    color=alt.Color("series:N", legend=alt.Legend(title=None, orient="bottom")),
                )
                .properties(height=base_height, width=width)
            )
            st.altair_chart(chart, use_container_width=False)
        else:
            st.info("Select at least one route or enable track to display.")

if export_btn:
    exp = st.session_state.get("exp")
    # Determine if we have any learned data
    has_data = exp is not None and getattr(exp, "latest_gen_df", None) is not None and not exp.latest_gen_df.empty
    if not has_data:
        st.warning("Run a simulation first to generate routes.")
    else:
        exp.export_generation_best_routes(export_base)
        st.success(f"Export completed: {export_base}.xlsx")

st.caption("Tip: increase generations to see learning over time.")
