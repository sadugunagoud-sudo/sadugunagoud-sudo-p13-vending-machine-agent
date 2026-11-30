"""State Diagram, ASCII Table, Mermaid, and SVG Waveform Generators for P13."""

from __future__ import annotations

import html
import math
from typing import Dict, List, Tuple

from .models import StateTable, StepTrace


def format_state_table_markdown(table: StateTable) -> str:
    """Format a Mealy StateTable as a clean Markdown/ASCII transition table."""
    coins = sorted(table.coins)
    headers = ["Present State"] + [f"Coin = {c} (Next / Rel" + (", Chg)" if table.has_change_return else ")") for c in coins]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for st in table.states:
        prefix = f"**{st} (reset)**" if st == table.reset_state else st
        row = [prefix]
        for c in coins:
            tr = table.transitions[st][c]
            if table.has_change_return:
                row.append(f"{tr.next_state} / {tr.release}, {tr.change}")
            else:
                row.append(f"{tr.next_state} / {tr.release}")
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def generate_mermaid_state_diagram(table: StateTable) -> str:
    """Generate a Mermaid stateDiagram-v2 representation of the Mealy FSM."""
    lines = ["stateDiagram-v2", f"    [*] --> {table.reset_state}"]
    grouped: Dict[Tuple[str, str], List[str]] = {}
    for st in table.states:
        for coin in sorted(table.coins):
            tr = table.transitions[st][coin]
            lbl = f"{coin} / rel={tr.release}" + (f", chg={tr.change}" if table.has_change_return else "")
            grouped.setdefault((st, tr.next_state), []).append(lbl)
    for (src, dst), labels in grouped.items():
        lines.append(f"    {src} --> {dst}: {' | '.join(labels)}")
    return "\n".join(lines)


def generate_state_diagram_svg(table: StateTable, title: str | None = None) -> str:
    """Generate a publication-quality pure-SVG Mealy state diagram."""
    n = len(table.states)
    width = 760
    height = 460
    cx, cy = width / 2.0, height / 2.0 + 18.0
    radius = 140.0 if n >= 3 else 120.0
    node_r = 34.0

    # Place states evenly on a circle (or horizontal line for 2 states)
    positions: Dict[str, Tuple[float, float]] = {}
    if n == 2:
        positions[table.states[0]] = (cx - 150.0, cy)
        positions[table.states[1]] = (cx + 150.0, cy)
    else:
        for idx, st in enumerate(table.states):
            angle = -math.pi / 2.0 + (2.0 * math.pi * idx) / max(n, 1)
            positions[st] = (cx + radius * math.cos(angle), cy + radius * math.sin(angle))

    # Group parallel transitions between same (src, dst)
    grouped: Dict[Tuple[str, str], List[str]] = {}
    has_release: Dict[Tuple[str, str], bool] = {}
    for st in table.states:
        for coin in sorted(table.coins):
            tr = table.transitions[st][coin]
            lbl = f"{coin} / {tr.release}" + (f",{tr.change}" if table.has_change_return else "")
            grouped.setdefault((st, tr.next_state), []).append(lbl)
            if tr.release == 1:
                has_release[(st, tr.next_state)] = True

    svg_parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        '<defs>',
        '  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#1e293b"/>',
        '  </marker>',
        '  <marker id="arrow-vend" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '    <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f766e"/>',
        '  </marker>',
        '</defs>',
        f'<rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'<text x="{width/2}" y="28" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="700" fill="#0f172a">{html.escape(title or table.name)}</text>',
        f'<text x="{width/2}" y="48" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="#475569">Price={table.price} | Coins={table.coins} | Change Return={"Yes" if table.has_change_return else "No"} | Format: coin / release' + (",change" if table.has_change_return else "") + '</text>',
    ]

    # Reset arrow into reset_state
    if table.reset_state in positions:
        rx, ry = positions[table.reset_state]
        svg_parts.append(
            f'<line x1="{rx - 85:.1f}" y1="{ry:.1f}" x2="{rx - node_r - 4:.1f}" y2="{ry:.1f}" stroke="#2563eb" stroke-width="2.2" marker-end="url(#arrow)"/>'
        )
        svg_parts.append(
            f'<text x="{rx - 90:.1f}" y="{ry - 8:.1f}" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="600" fill="#2563eb">reset</text>'
        )

    # Edges
    for (src, dst), labels in grouped.items():
        if src not in positions or dst not in positions:
            continue
        x1, y1 = positions[src]
        x2, y2 = positions[dst]
        label_text = " | ".join(labels)
        is_vend = has_release.get((src, dst), False)
        stroke = "#0f766e" if is_vend else "#334155"
        marker = "url(#arrow-vend)" if is_vend else "url(#arrow)"

        if src == dst:
            # Self-loop pointing outward from circle center
            vx, vy = (x1 - cx), (y1 - cy)
            vlen = math.hypot(vx, vy) or 1.0
            ux, uy = vx / vlen, vy / vlen
            if n == 2 and abs(vy) < 1e-3:
                ux, uy = 0.0, -1.0
            px, py = -uy, ux
            sx = x1 + (ux * 0.8 + px * 0.5) * node_r
            sy = y1 + (uy * 0.8 + py * 0.5) * node_r
            ex = x1 + (ux * 0.8 - px * 0.5) * node_r
            ey = y1 + (uy * 0.8 - py * 0.5) * node_r
            c1x = x1 + (ux * 2.5 + px * 1.4) * node_r
            c1y = y1 + (uy * 2.5 + py * 1.4) * node_r
            c2x = x1 + (ux * 2.5 - px * 1.4) * node_r
            c2y = y1 + (uy * 2.5 - py * 1.4) * node_r
            lx = x1 + ux * (node_r + 56)
            ly = y1 + uy * (node_r + 56)
            svg_parts.append(
                f'<path d="M {sx:.1f} {sy:.1f} C {c1x:.1f} {c1y:.1f}, {c2x:.1f} {c2y:.1f}, {ex:.1f} {ey:.1f}" '
                f'fill="none" stroke="{stroke}" stroke-width="1.8" marker-end="{marker}"/>'
            )
            svg_parts.append(
                f'<rect x="{lx - 42:.1f}" y="{ly - 11:.1f}" width="84" height="18" rx="4" fill="#ffffff" fill-opacity="0.9"/>'
            )
            svg_parts.append(
                f'<text x="{lx:.1f}" y="{ly + 2:.1f}" text-anchor="middle" font-family="Consolas, monospace" font-size="11" font-weight="600" fill="{stroke}">{html.escape(label_text)}</text>'
            )
        else:
            dx, dy = x2 - x1, y2 - y1
            dist = math.hypot(dx, dy) or 1.0
            ux, uy = dx / dist, dy / dist
            nx, ny = -uy, ux
            # Curve offset strongly when reverse edge exists so opposite arrows and labels never collide
            has_reverse = (dst, src) in grouped
            curve = 66.0 if has_reverse else 24.0
            start_off = 9.0 if has_reverse else 4.0
            sx = x1 + ux * node_r + nx * start_off
            sy = y1 + uy * node_r + ny * start_off
            ex = x2 - ux * (node_r + 3.0) + nx * start_off
            ey = y2 - uy * (node_r + 3.0) + ny * start_off
            ctrl_x = (x1 + x2) / 2.0 + nx * curve
            ctrl_y = (y1 + y2) / 2.0 + ny * curve
            # Exact quadratic Bezier midpoint + small outward nudge
            lx = 0.25 * sx + 0.5 * ctrl_x + 0.25 * ex + nx * (8.0 if has_reverse else 4.0)
            ly = 0.25 * sy + 0.5 * ctrl_y + 0.25 * ey + ny * (8.0 if has_reverse else 4.0)
            svg_parts.append(
                f'<path d="M {sx:.1f} {sy:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f} {ex:.1f} {ey:.1f}" '
                f'fill="none" stroke="{stroke}" stroke-width="1.9" marker-end="{marker}"/>'
            )
            box_w = max(56, len(label_text) * 7 + 12)
            svg_parts.append(
                f'<rect x="{lx - box_w/2:.1f}" y="{ly - 10:.1f}" width="{box_w:.1f}" height="18" rx="4" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.8"/>'
            )
            svg_parts.append(
                f'<text x="{lx:.1f}" y="{ly + 3:.1f}" text-anchor="middle" font-family="Consolas, monospace" font-size="11" font-weight="600" fill="{stroke}">{html.escape(label_text)}</text>'
            )

    # Nodes
    for st in table.states:
        x, y = positions[st]
        is_reset = st == table.reset_state
        fill = "#eff6ff" if is_reset else "#f8fafc"
        stroke = "#2563eb" if is_reset else "#1e293b"
        svg_parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{node_r}" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>'
        )
        if is_reset:
            svg_parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{node_r - 5}" fill="none" stroke="{stroke}" stroke-width="1.2"/>'
            )
        svg_parts.append(
            f'<text x="{x:.1f}" y="{y + 5:.1f}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#0f172a">{html.escape(st)}</text>'
        )

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def generate_waveform_svg(trace: List[StepTrace], title: str) -> str:
    """Render a cycle-by-cycle digital timing diagram SVG for a coin sequence trace."""
    n = len(trace)
    left_margin = 135
    col_w = 88
    width = left_margin + max(n, 1) * col_w + 30
    height = 310

    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'<text x="{width/2}" y="24" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
    ]

    rows = [
        ("CLK", 55),
        ("Coin Input", 105),
        ("State Q(t)", 155),
        ("Release (REL)", 205),
        ("Change (CHG)", 255),
    ]
    for label, y in rows:
        parts.append(
            f'<text x="{left_margin - 12}" y="{y + 18}" text-anchor="end" font-family="Consolas, monospace" font-size="12" font-weight="600" fill="#334155">{label}</text>'
        )
        parts.append(
            f'<line x1="{left_margin}" y1="{y + 32}" x2="{width - 20}" y2="{y + 32}" stroke="#e2e8f0" stroke-width="1"/>'
        )

    # Vertical cycle grid lines and cycle labels
    for i in range(n + 1):
        x = left_margin + i * col_w
        parts.append(
            f'<line x1="{x}" y1="45" x2="{x}" y2="290" stroke="#cbd5e1" stroke-dasharray="3,3" stroke-width="1"/>'
        )
        if i < n:
            parts.append(
                f'<text x="{x + col_w/2}" y="44" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="#64748b">t={i}</text>'
            )

    # CLK square wave
    clk_y_hi, clk_y_lo = 58, 82
    clk_path = [f"M {left_margin} {clk_y_lo}"]
    for i in range(n):
        x = left_margin + i * col_w
        mid = x + col_w / 2
        nxt = x + col_w
        clk_path.append(f"L {x} {clk_y_lo} L {mid} {clk_y_lo} L {mid} {clk_y_hi} L {nxt} {clk_y_hi} L {nxt} {clk_y_lo}")
    parts.append(f'<path d="{" ".join(clk_path)}" fill="none" stroke="#2563eb" stroke-width="2"/>')

    # Bus boxes for Coin Input and State Q(t)
    for i, st in enumerate(trace):
        x = left_margin + i * col_w
        # Coin box
        parts.append(
            f'<rect x="{x + 3}" y="106" width="{col_w - 6}" height="24" rx="4" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.3"/>'
        )
        parts.append(
            f'<text x="{x + col_w/2}" y="122" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#1d4ed8">{st.coin}</text>'
        )
        # State box
        parts.append(
            f'<rect x="{x + 3}" y="156" width="{col_w - 6}" height="24" rx="4" fill="#f1f5f9" stroke="#475569" stroke-width="1.3"/>'
        )
        parts.append(
            f'<text x="{x + col_w/2}" y="172" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#0f172a">{html.escape(st.present_state)}->{html.escape(st.actual_next_state)}</text>'
        )

    # Release waveform
    rel_hi, rel_lo = 207, 232
    rel_path = []
    for i, st in enumerate(trace):
        x = left_margin + i * col_w
        y = rel_hi if st.actual_release == 1 else rel_lo
        if i == 0:
            rel_path.append(f"M {x} {y}")
        else:
            rel_path.append(f"L {x} {y}")
        rel_path.append(f"L {x + col_w} {y}")
        if st.actual_release == 1:
            parts.append(
                f'<rect x="{x + 1}" y="{rel_hi}" width="{col_w - 2}" height="{rel_lo - rel_hi}" fill="#14b8a6" fill-opacity="0.18"/>'
            )
            parts.append(
                f'<text x="{x + col_w/2}" y="{rel_hi + 16}" text-anchor="middle" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="#0f766e">REL=1</text>'
            )
    parts.append(f'<path d="{" ".join(rel_path)}" fill="none" stroke="#0f766e" stroke-width="2.2"/>')

    # Change bus boxes
    for i, st in enumerate(trace):
        x = left_margin + i * col_w
        active = st.actual_change > 0
        fill = "#fef3c7" if active else "#f8fafc"
        stroke = "#d97706" if active else "#94a3b8"
        parts.append(
            f'<rect x="{x + 3}" y="256" width="{col_w - 6}" height="24" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>'
        )
        parts.append(
            f'<text x="{x + col_w/2}" y="272" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#92400e">{st.actual_change}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def generate_gate_comparison_chart_svg(rows: List[Dict[str, object]]) -> str:
    """Generate an SVG grouped bar chart comparing gate counts with vs without don't-cares."""
    width = 820
    height = 380
    margin_l, margin_r, margin_t, margin_b = 65, 30, 55, 75
    plot_w = width - margin_l - margin_r
    plot_h = height - margin_t - margin_b

    max_gates = max([max(int(r["gates_with_dc"]), int(r["gates_no_dc"])) for r in rows] + [10])
    y_max = int(math.ceil(max_gates / 5.0) * 5)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'<text x="{width/2}" y="26" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" fill="#0f172a">Quine-McCluskey Gate Count Across P13 Tasks (With vs. Without Don\'t-Cares)</text>',
        # Legend
        f'<rect x="{width - 280}" y="36" width="12" height="12" fill="#2563eb" rx="2"/>',
        f'<text x="{width - 262}" y="46" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="#334155">With Don\'t-Cares</text>',
        f'<rect x="{width - 150}" y="36" width="12" height="12" fill="#94a3b8" rx="2"/>',
        f'<text x="{width - 132}" y="46" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="#334155">Without Don\'t-Cares</text>',
    ]

    # Grid lines
    for tick in range(0, y_max + 1, max(1, y_max // 5)):
        y = margin_t + plot_h - (tick / y_max) * plot_h
        parts.append(f'<line x1="{margin_l}" y1="{y:.1f}" x2="{width - margin_r}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'<text x="{margin_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-family="Consolas, monospace" font-size="11" fill="#475569">{tick}</text>')

    parts.append(f'<line x1="{margin_l}" y1="{margin_t}" x2="{margin_l}" y2="{margin_t + plot_h}" stroke="#334155" stroke-width="1.5"/>')
    parts.append(f'<line x1="{margin_l}" y1="{margin_t + plot_h}" x2="{width - margin_r}" y2="{margin_t + plot_h}" stroke="#334155" stroke-width="1.5"/>')

    group_w = plot_w / max(len(rows), 1)
    bar_w = min(22.0, group_w * 0.32)

    for idx, r in enumerate(rows):
        gx = margin_l + idx * group_w + group_w / 2.0
        g_dc = int(r["gates_with_dc"])
        g_ndc = int(r["gates_no_dc"])

        h1 = (g_dc / y_max) * plot_h
        h2 = (g_ndc / y_max) * plot_h
        y1 = margin_t + plot_h - h1
        y2 = margin_t + plot_h - h2

        parts.append(f'<rect x="{gx - bar_w - 2:.1f}" y="{y1:.1f}" width="{bar_w:.1f}" height="{h1:.1f}" fill="#2563eb" rx="2"/>')
        parts.append(f'<text x="{gx - bar_w/2 - 2:.1f}" y="{y1 - 4:.1f}" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#1e40af">{g_dc}</text>')

        parts.append(f'<rect x="{gx + 2:.1f}" y="{y2:.1f}" width="{bar_w:.1f}" height="{h2:.1f}" fill="#94a3b8" rx="2"/>')
        parts.append(f'<text x="{gx + bar_w/2 + 2:.1f}" y="{y2 - 4:.1f}" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#475569">{g_ndc}</text>')

        parts.append(f'<text x="{gx:.1f}" y="{margin_t + plot_h + 18:.1f}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" fill="#0f172a">{html.escape(str(r["task_id"]))}</text>')
        parts.append(f'<text x="{gx:.1f}" y="{margin_t + plot_h + 33:.1f}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="9" fill="#64748b">P{r["price"]}/{"Chg" if r["has_change"] else "NoChg"}</text>')

    parts.append(f'<text x="18" y="{margin_t + plot_h/2}" text-anchor="middle" transform="rotate(-90 18 {margin_t + plot_h/2})" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="600" fill="#334155">Gate Count (AND / OR / NOT / BUF)</text>')
    parts.append("</svg>")
    return "\n".join(parts)
