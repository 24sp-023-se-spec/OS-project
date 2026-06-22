from __future__ import annotations

import time
from typing import List

import numpy as np
import pandas as pd
import streamlit as st

import facade as fc                      # streamlit-facade — the UI kit
from middleware import facade as bank    # the project's Banker's facade (algorithm side)


FONT_LINK = (
    "https://fonts.googleapis.com/css2?"
    "family=DM+Sans:wght@400;500;600;700&"
    "family=JetBrains+Mono:wght@400;500;700&display=swap"
)


# Ready-made demo scenarios. Each preset seeds the whole Setup page (sizes,
# available pool, both matrices, and a pre-filled request) so any case can be
# shown in one click. "Custom" is the sentinel that leaves edits untouched.
PRESETS = {
    "Classic - Safe (textbook)": {
        "p": 5, "r": 3, "avail": [3, 3, 2],
        "mx": [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
        "al": [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
        "req": (1, [1, 0, 2]),
        "note": "The canonical OS example - SAFE. Sequence P1, P3, P0, P2, P4. "
                "The pre-filled request for P1 is APPROVED.",
    },
    "Deadlock - Unsafe": {
        "p": 3, "r": 3, "avail": [0, 0, 0],
        "mx": [[2, 2, 2], [2, 2, 2], [2, 2, 2]],
        "al": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        "req": (0, [0, 0, 0]),
        "note": "No free instances - no process can ever finish. UNSAFE; opens the deadlock diagnosis.",
    },
    "Request - WAIT": {
        "p": 2, "r": 2, "avail": [3, 1],
        "mx": [[4, 2], [2, 3]],
        "al": [[2, 1], [1, 1]],
        "req": (1, [0, 2]),
        "note": "Base state is SAFE. The pre-filled request asks for 2 of B but only 1 is free, so it WAITs.",
    },
    "Request - REJECTED": {
        "p": 2, "r": 2, "avail": [3, 1],
        "mx": [[4, 2], [2, 3]],
        "al": [[2, 1], [1, 1]],
        "req": (0, [3, 0]),
        "note": "Base state is SAFE. The pre-filled request exceeds P0's maximum claim, so it is REJECTED.",
    },
    "Minimal - Single resource": {
        "p": 3, "r": 1, "avail": [2],
        "mx": [[2], [1], [3]],
        "al": [[1], [0], [1]],
        "req": (2, [1]),
        "note": "Smallest case - one resource type. SAFE; ideal for explaining Need = Max - Allocation.",
    },
    "Custom - free edit": None,
}


def _seed_matrix(src, p: int, r: int) -> np.ndarray:
    """Build a (p, r) int matrix, filling the overlap from a preset source."""
    out = np.zeros((p, r), dtype=int)
    if src:
        for i in range(min(p, len(src))):
            for j in range(min(r, len(src[i]))):
                out[i][j] = int(src[i][j])
    return out


# --------------------------------------------------------------------------- #
#  Supplementary CSS — token-based so it tracks the facade theme               #
# --------------------------------------------------------------------------- #
def _inject_extra_css() -> None:
    st.markdown(
        """
        <style>
        .tbar { display: flex; align-items: center; justify-content: space-between;
            padding: 12px 18px; border: 1px solid var(--border); border-radius: calc(var(--radius) * 1.5);
            background: linear-gradient(90deg, color-mix(in srgb, var(--primary) 8%, var(--background)), var(--background));
            margin-bottom: 14px; }
        .tbar-l { font-family: var(--font-mono); font-weight: 700; font-size: 13px; letter-spacing: 1.5px;
            color: var(--foreground); }
        .tbar-tick { font-family: var(--font-mono); font-size: 11px; color: var(--muted-foreground); margin-left: 8px; }
        .pill { font-family: var(--font-mono); font-weight: 700; font-size: 12px; letter-spacing: 1px;
            padding: 6px 14px; border-radius: 999px; display: inline-flex; align-items: center; gap: 8px; }
        .pill .dot { width: 8px; height: 8px; border-radius: 50%; animation: blink 1.6s ease-in-out infinite; }
        .pill.safe   { background: color-mix(in srgb, var(--primary) 16%, var(--background)); color: var(--primary);
            border: 1px solid color-mix(in srgb, var(--primary) 45%, var(--border)); }
        .pill.safe .dot { background: var(--primary); }
        .pill.unsafe { background: color-mix(in srgb, var(--destructive) 14%, var(--background)); color: var(--destructive);
            border: 1px solid color-mix(in srgb, var(--destructive) 45%, var(--border)); }
        .pill.unsafe .dot { background: var(--destructive); }
        .pill.standby { background: var(--muted); color: var(--muted-foreground); border: 1px solid var(--border); }
        .pill.standby .dot { background: var(--muted-foreground); }
        @keyframes blink { 0%,100%{opacity:1} 50%{opacity:.35} }

        .panel { background: var(--background); border: 1px solid var(--border);
            border-radius: calc(var(--radius) * 1.6); padding: 18px 20px; height: 100%; }
        .panel-h { font-family: var(--font-mono); font-size: 10.5px; letter-spacing: 2.5px;
            color: var(--muted-foreground); text-transform: uppercase; margin-bottom: 14px; font-weight: 700; }

        .gauge { position: relative; width: 184px; height: 184px; border-radius: 50%;
            margin: 4px auto 0; display: flex; align-items: center; justify-content: center; transition: background .6s ease; }
        .gauge::after { content: ""; position: absolute; inset: 16px; border-radius: 50%;
            background: var(--background); border: 1px solid var(--border); }
        .gauge-center { position: relative; z-index: 1; text-align: center; }
        .gauge-state { font-family: var(--font-sans); font-weight: 700; font-size: 30px; letter-spacing: -0.5px; line-height: 1; }
        .gauge-meta { font-family: var(--font-mono); font-size: 10.5px; color: var(--muted-foreground); margin-top: 6px; }

        .v-row { display: grid; grid-template-columns: 20px 1fr 54px; align-items: center; gap: 10px; margin: 9px 0; }
        .v-name { font-family: var(--font-mono); font-weight: 700; color: var(--foreground); }
        .v-num  { font-family: var(--font-mono); font-size: 12px; color: var(--muted-foreground); text-align: right; }
        .v-segs { display: flex; flex-wrap: wrap; gap: 3px; }
        .seg { width: 13px; height: 20px; border-radius: 3px; }
        .seg.on  { background: var(--primary); }
        .seg.off { background: transparent; border: 1px dashed var(--border); }
        .v-bar { height: 12px; border-radius: 999px; background: var(--muted); border: 1px solid var(--border); overflow: hidden; }
        .v-bar-fill { height: 100%; background: var(--primary); animation: grow .9s ease both; }
        .v-empty { color: var(--muted-foreground); font-family: var(--font-mono); }
        @keyframes grow { from { width: 0 } }

        .kpi { border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px; margin-bottom: 10px;
            background: color-mix(in srgb, var(--muted) 50%, var(--background)); }
        .kpi-v { font-family: var(--font-mono); font-weight: 700; font-size: 25px; line-height: 1; }
        .kpi-l { font-family: var(--font-mono); font-size: 10px; letter-spacing: 1.5px; text-transform: uppercase;
            color: var(--muted-foreground); margin-top: 5px; font-weight: 700; }

        .zone { display: flex; align-items: center; gap: 14px; margin: 4px 0 6px; }
        .zone-n { font-family: var(--font-mono); font-weight: 700; font-size: 12px; color: var(--primary-foreground);
            background: var(--primary); border-radius: 6px; padding: 3px 9px; }
        .zone-t { font-family: var(--font-sans); font-weight: 700; font-size: 20px; color: var(--foreground); letter-spacing: -0.4px; }
        .zone-s { font-size: 12.5px; color: var(--muted-foreground); }
        .zone-rule { flex: 1; height: 1px; background: var(--border); }
        .ey { font-family: var(--font-mono); font-size: 10.5px; letter-spacing: 2px; text-transform: uppercase;
            color: var(--muted-foreground); font-weight: 700; }

        .seq { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin: 6px 0; }
        .seq-chip, .seq-bad { font-family: var(--font-mono); font-weight: 700; font-size: 14px;
            padding: 7px 13px; border-radius: var(--radius); animation: chip .4s cubic-bezier(.2,.8,.2,1) both; }
        .seq-chip { background: var(--primary); color: var(--primary-foreground); }
        .seq-bad  { background: var(--destructive); color: #fff; }
        .seq-arrow { color: var(--muted-foreground); font-weight: 800; }
        @keyframes chip { from { opacity: 0; transform: translateY(6px) scale(.85) } to { opacity: 1; transform: none } }

        .hm { border-collapse: separate; border-spacing: 5px; width: 100%; }
        .hm th { font-family: var(--font-mono); font-size: 12px; color: var(--muted-foreground); font-weight: 700; padding: 2px 4px; }
        .hm td.k { font-family: var(--font-mono); font-weight: 700; color: var(--muted-foreground); text-align: right; padding-right: 8px; }
        .hm td.c { font-family: var(--font-mono); font-weight: 700; text-align: center; color: var(--foreground);
            border: 1px solid var(--border); border-radius: var(--radius); padding: 9px 0; min-width: 46px; animation: cell .4s ease both; }
        @keyframes cell { from { opacity: 0; transform: scale(.9) } to { opacity: 1; transform: none } }

        /* Time-stepped simulation */
        .tl { display: flex; align-items: center; flex-wrap: wrap; gap: 0; margin: 12px 0 6px; }
        .tl-node { width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
            font-family: var(--font-mono); font-weight: 700; font-size: 11px; border: 1px solid var(--border);
            color: var(--muted-foreground); background: var(--background); transition: all .25s ease; }
        .tl-node.on { background: var(--primary); color: var(--primary-foreground); border-color: var(--primary); }
        .tl-node.cur { box-shadow: 0 0 0 4px color-mix(in srgb, var(--primary) 28%, transparent); }
        .tl-seg { width: 26px; height: 2px; background: var(--border); }
        .tl-seg.on { background: var(--primary); }
        .clock { font-family: var(--font-mono); font-size: 13px; color: var(--muted-foreground); margin: 8px 0 2px; }
        .balance { font-family: var(--font-mono); font-weight: 700; font-size: 22px; color: var(--foreground); }

        .txn { display: grid; grid-template-columns: 70px 56px 1fr; gap: 12px; align-items: center;
            padding: 10px 14px; border: 1px solid var(--border); border-left: 3px solid var(--primary);
            border-radius: var(--radius); margin-bottom: 6px; background: var(--background); animation: up .4s ease both; }
        .txn.dim { border-left-color: var(--border); opacity: .45; }
        .txn-id { font-family: var(--font-mono); font-size: 10.5px; color: var(--muted-foreground); letter-spacing: 1px; }
        .txn-p { font-family: var(--font-mono); font-weight: 700; background: var(--primary); color: var(--primary-foreground);
            text-align: center; border-radius: 6px; padding: 4px 0; }
        .txn-b { font-family: var(--font-mono); font-size: 12px; color: var(--muted-foreground); }
        .txn-b b { color: var(--foreground); }
        @keyframes up { from { opacity: 0; transform: translateY(8px) } to { opacity: 1; transform: none } }

        .wall { border: 1px dashed color-mix(in srgb, var(--destructive) 55%, var(--border));
            background: color-mix(in srgb, var(--destructive) 8%, var(--background)); color: var(--destructive);
            border-radius: var(--radius); padding: 10px 14px; text-align: center; font-family: var(--font-mono);
            font-weight: 700; letter-spacing: 1px; font-size: 12px; margin: 12px 0; }

        /* ---- Sidebar (dark chrome) ---- */
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding: 0.5rem 1.1rem 1.5rem; }
        section[data-testid="stSidebar"] .ey { color: rgba(255,255,255,0.42) !important; margin: 6px 0 10px !important; }
        section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.12) !important; margin: 1rem 0 !important; }
        /* labelled separator text */
        section[data-testid="stSidebar"] [data-testid="stMarkdown"] span { color: rgba(255,255,255,0.55); }

        /* nav buttons -> full-width, left-aligned list items */
        section[data-testid="stSidebar"] [data-testid="stButton"] { width: 100% !important; margin: 0 !important; }
        section[data-testid="stSidebar"] [data-testid="stButton"] > button {
            width: 100% !important; min-width: 0 !important;
            display: flex !important; justify-content: flex-start !important; text-align: left !important;
            background: transparent !important; color: rgba(255,255,255,0.82) !important;
            border: 1px solid transparent !important; border-radius: 10px !important;
            padding: 9px 13px !important; margin: 3px 0 !important;
            font-weight: 600 !important; font-size: 0.9rem !important;
            transition: background .15s, border-color .15s, color .15s !important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] > button > div,
        section[data-testid="stSidebar"] [data-testid="stButton"] > button p {
            width: 100% !important; text-align: left !important; justify-content: flex-start !important; margin: 0 !important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] > button:hover {
            background: rgba(255,255,255,0.08) !important; border-color: rgba(255,255,255,0.14) !important;
            color: #ffffff !important; transform: none !important; box-shadow: none !important;
        }
        section[data-testid="stSidebar"] [data-testid="stButton"] > button:disabled {
            color: rgba(255,255,255,0.30) !important; background: transparent !important;
            border-color: transparent !important; cursor: default !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- #
#  Presentation helpers (no algorithm logic)                                   #
# --------------------------------------------------------------------------- #
def _zone(num: str, title: str, sub: str = "") -> None:
    st.markdown(
        f"<div class='zone'><span class='zone-n'>{num}</span>"
        f"<span class='zone-t'>{title}</span><span class='zone-s'>{sub}</span>"
        f"<span class='zone-rule'></span></div>",
        unsafe_allow_html=True,
    )


def _gauge(kind: str, finished: int, total: int, label: str, meta: str = None) -> str:
    ring = {"safe": "var(--primary)", "unsafe": "var(--destructive)",
            "standby": "var(--muted-foreground)"}[kind]
    deg = 360.0 * finished / max(total, 1) if kind != "standby" else 0.0
    if meta is None:
        meta = f"{finished}/{total} processes can finish"
    return (
        f"<div class='gauge' style='background: conic-gradient({ring} {deg:.1f}deg, var(--muted) {deg:.1f}deg);'>"
        f"<div class='gauge-center'>"
        f"<div class='gauge-state' style='color:{ring}'>{label}</div>"
        f"<div class='gauge-meta'>{meta}</div>"
        f"</div></div>"
    )


def _vault(allocated, available, names) -> str:
    rows = ""
    for i, name in enumerate(names):
        a = int(allocated[i])
        f = int(available[i])
        total = a + f
        if total == 0:
            segs = "<span class='v-empty'>-</span>"
        elif total <= 18:
            segs = "".join("<span class='seg on'></span>" for _ in range(a)) + \
                   "".join("<span class='seg off'></span>" for _ in range(f))
        else:
            pct = 100 * a / max(total, 1)
            segs = f"<div class='v-bar'><div class='v-bar-fill' style='width:{pct:.0f}%'></div></div>"
        rows += (f"<div class='v-row'><div class='v-name'>{name}</div>"
                 f"<div class='v-segs'>{segs}</div><div class='v-num'>{a}/{total}</div></div>")
    return rows


def _kpi_chip(label: str, value, accent: str) -> str:
    return (f"<div class='kpi'><div class='kpi-v' style='color:{accent}'>{value}</div>"
            f"<div class='kpi-l'>{label}</div></div>")


def _heat_matrix(matrix, columns, index, token: str = "--primary") -> str:
    arr = np.array(matrix, dtype=float)
    vmax = max(arr.max(), 1.0) if arr.size else 1.0
    head = "".join(f"<th>{c}</th>" for c in columns)
    rows = ""
    delay = 0.0
    for i, row in enumerate(arr):
        cells = f"<td class='k'>{index[i]}</td>"
        for val in row:
            pct = int(round((0.10 + 0.55 * (float(val) / vmax)) * 100))
            bg = f"color-mix(in srgb, var({token}) {pct}%, var(--muted))"
            cells += f"<td class='c' style='background:{bg}; animation-delay:{delay:.2f}s'>{int(val)}</td>"
            delay += 0.02
        rows += f"<tr>{cells}</tr>"
    return f"<table class='hm'><tr><th></th>{head}</tr>{rows}</table>"


def _flow(seq, bad: bool = False) -> str:
    cls = "seq-bad" if bad else "seq-chip"
    chips = ""
    for i, p in enumerate(seq):
        chips += f"<span class='{cls}' style='animation-delay:{i*0.08:.2f}s'>{p}</span>"
        if not bad and i < len(seq) - 1:
            chips += "<span class='seq-arrow'>&rarr;</span>"
    return f"<div class='seq'>{chips}</div>"


def _build_step_trace(available, allocation_matrix, need_matrix, safe_sequence):
    """Replay the safe sequence to expose the evolving Work vector (presentation only)."""
    work = np.array(available, dtype=int)
    alloc = np.array(allocation_matrix, dtype=int)
    need = np.array(need_matrix, dtype=int)
    steps = []
    for label in safe_sequence:
        p = int(label[1:])
        before = work.copy()
        work = work + alloc[p]
        steps.append({
            "Step": len(steps) + 1, "Process": label,
            "Work (before)": before.tolist(), "Need": need[p].tolist(),
            "Releases (Alloc)": alloc[p].tolist(), "Work (after)": work.tolist(),
        })
    return steps


def _timeline_axis(n: int, k: int) -> str:
    nodes = ""
    for t in range(n + 1):
        cls = "tl-node" + (" on" if t <= k else "") + (" cur" if t == k else "")
        nodes += f"<div class='{cls}'>t{t}</div>"
        if t < n:
            nodes += f"<div class='tl-seg {'on' if t < k else ''}'></div>"
    return f"<div class='tl'>{nodes}</div>"


def _ledger_rows(steps, k: int) -> str:
    html = ""
    for idx, s in enumerate(steps):
        dim = "" if idx < k else " dim"
        html += (
            f"<div class='txn{dim}'>"
            f"<div class='txn-id'>t{idx} - t{idx + 1}</div>"
            f"<div class='txn-p'>{s['Process']}</div>"
            "<div class='txn-b'>"
            f"hold <b>{s['Work (before)']}</b> &ge; claim <b>{s['Need']}</b> ok, "
            f"repay <b>{s['Releases (Alloc)']}</b> &rarr; balance <b>{s['Work (after)']}</b>"
            "</div></div>"
        )
    return html


def _deadlock_analysis(available, allocation, need):
    """Replay the partial progression for an UNSAFE state (presentation only)."""
    work = np.array(available, dtype=int)
    alloc = np.array(allocation, dtype=int)
    nd = np.array(need, dtype=int)
    n = len(nd)
    finished = [False] * n
    order: List[int] = []
    progressed = True
    while progressed:
        progressed = False
        for p in range(n):
            if not finished[p] and np.all(nd[p] <= work):
                work = work + alloc[p]
                finished[p] = True
                order.append(p)
                progressed = True
                break
    blocked = [p for p in range(n) if not finished[p]]
    return order, blocked, work.tolist()


def _deficit_table(blocked, need, work_final, resource_names, process_names) -> str:
    nd = np.array(need, dtype=int)
    work = np.array(work_final, dtype=int)
    head = "".join(f"<th>{c}</th>" for c in resource_names)
    rows = ""
    delay = 0.0
    for p in blocked:
        cells = f"<td class='k'>{process_names[p]}</td>"
        for r, _ in enumerate(resource_names):
            need_v = int(nd[p][r])
            short = need_v - int(work[r])
            if short > 0:
                bg = "color-mix(in srgb, var(--destructive) 22%, var(--muted))"
                extra = f"<span style='font-size:10px;opacity:.8'> -{short}</span>"
            else:
                bg = "color-mix(in srgb, var(--primary) 20%, var(--muted))"
                extra = "<span style='font-size:10px;opacity:.7'> ok</span>"
            cells += f"<td class='c' style='background:{bg}; animation-delay:{delay:.2f}s'>{need_v}{extra}</td>"
            delay += 0.03
        rows += f"<tr>{cells}</tr>"
    work_cells = "".join(
        f"<td class='c' style='background:color-mix(in srgb, var(--primary) 16%, var(--muted))'>{int(v)}</td>"
        for v in work)
    return (f"<table class='hm'><tr><th></th>{head}</tr>"
            f"<tr><td class='k' style='color:var(--primary)'>Work</td>{work_cells}</tr>{rows}</table>")


# --------------------------------------------------------------------------- #
#  Page 1 - Setup (preset + inputs)                                            #
# --------------------------------------------------------------------------- #
def _render_setup() -> None:
    st.markdown(
        "<div class='tbar'><div class='tbar-l'>BANKERS ALGORITHM FOR DEADLOCK AVOIDANCE"
        "<span class='tbar-tick'></span></div></div>",
        unsafe_allow_html=True,
    )

    # ---- Scenario & configuration ----
    _zone("01", "Scenario & Configuration", "Choose a preset or set the system size")
    pc1, pc2 = st.columns([3, 1])
    with pc1:
        preset_name = st.selectbox("Scenario preset", list(PRESETS.keys()), key="preset_sel")
    with pc2:
        st.markdown("<div class='ey' style='margin-bottom:6px;'>&nbsp;</div>", unsafe_allow_html=True)
        reset = fc.Button("Reset scenario", icon="refresh", key="reset_btn")

    if PRESETS[preset_name] is not None and preset_name != st.session_state._applied:
        st.session_state._cfg = PRESETS[preset_name]
        st.session_state._applied = preset_name
        st.session_state._seed += 1
        st.session_state.sim = None
        st.session_state.request = None
        st.rerun()
    if PRESETS[preset_name] is None:
        # Custom - free edit: drop the scenario banner, keep the current editors.
        st.session_state._applied = None
    if reset:
        st.session_state._seed += 1
        st.session_state.sim = None
        st.session_state.request = None
        st.rerun()

    cfg = st.session_state._cfg
    seed = st.session_state._seed

    cc1, cc2 = st.columns(2)
    with cc1:
        num_processes = st.slider("Processes", 2, 10, int(cfg["p"]), key=f"np_{seed}")
    with cc2:
        num_resources = st.slider("Resource types", 1, 5, int(cfg["r"]), key=f"nr_{seed}")

    resource_names = [chr(65 + i) for i in range(num_resources)]
    process_names = [f"P{i}" for i in range(num_processes)]

    st.markdown("<div class='ey'>Available instances</div>", unsafe_allow_html=True)
    av = cfg.get("avail", [])
    available_input: List[int] = []
    acols = st.columns(num_resources)
    for i, c in enumerate(acols):
        val = int(av[i]) if i < len(av) else 0
        available_input.append(
            c.number_input(resource_names[i], min_value=0, value=val, step=1, key=f"avail_{seed}_{i}"))

    # ---- System state ----
    _zone("02", "System State", "Edit the Max-demand and Allocation matrices")
    if st.session_state._applied:
        fc.Alert(cfg["note"], variant="info", title=f"Scenario - {st.session_state._applied}")

    col_max, col_alloc = st.columns(2)
    with col_max:
        st.markdown("<div class='ey'>Max demand</div>", unsafe_allow_html=True)
        edited_max_df = st.data_editor(
            pd.DataFrame(_seed_matrix(cfg.get("mx"), num_processes, num_resources),
                         columns=resource_names, index=process_names),
            key=f"max_{seed}", use_container_width=True)
    with col_alloc:
        st.markdown("<div class='ey'>Allocation</div>", unsafe_allow_html=True)
        edited_alloc_df = st.data_editor(
            pd.DataFrame(_seed_matrix(cfg.get("al"), num_processes, num_resources),
                         columns=resource_names, index=process_names),
            key=f"alloc_{seed}", use_container_width=True)

    max_matrix = edited_max_df.values.tolist()
    allocation_matrix = edited_alloc_df.values.tolist()

    state, errors = bank.build_state(
        num_processes=num_processes, num_resources=num_resources,
        resource_names=resource_names, process_names=process_names,
        available=available_input, max_matrix=max_matrix, allocation_matrix=allocation_matrix)
    for e in errors:
        fc.Alert(e, variant="error", title="Invalid input")

    fc.Separator()
    if fc.Button("Run safety analysis", icon="check", disabled=bool(errors), key="run_safety"):
        with fc.Spinner("Auditing the treasury..."):
            time.sleep(0.6)
        if state is not None:
            st.session_state.sim = {
                "result": bank.run_safety(state),
                "state": state,
                "req_default": cfg.get("req"),
            }
            st.session_state.request = None
            st.session_state.page = "simulation"
            st.rerun()
    st.caption("Running the analysis opens the Simulation page.")


# --------------------------------------------------------------------------- #
#  Page 2 - Simulation (results, time-stepped)                                 #
# --------------------------------------------------------------------------- #
def _render_simulation() -> None:
    sim = st.session_state.sim
    if sim is None:
        fc.Alert("No analysis yet. Configure the system on the Setup page and run it.",
                 variant="warning", title="Nothing to simulate")
        if fc.Button("Go to setup", icon="arrow-right", key="goto_setup"):
            st.session_state.page = "setup"
            st.rerun()
        return

    result = sim["result"]
    state = sim["state"]
    rnames = list(state.resource_names)
    pnames = list(state.process_names)
    available = list(state.available)
    allocation = [list(r) for r in state.allocation_matrix]
    nprocs = state.num_processes
    nres = state.num_resources

    total_alloc = np.array(allocation, dtype=int).sum(axis=0)
    free_total = int(np.sum(available))
    units = int(total_alloc.sum()) + free_total
    load = 100 * int(total_alloc.sum()) / max(units, 1)

    if result.ok:
        g_kind, g_fin, g_lab = "safe", nprocs, "SAFE"
        pill_cls, pill_lab = "safe", "SAFE STATE"
    else:
        order_d, _b, _w = _deadlock_analysis(available, allocation, result.need_matrix)
        g_kind, g_fin, g_lab = "unsafe", len(order_d), "UNSAFE"
        pill_cls, pill_lab = "unsafe", "DEADLOCK RISK"

    # ---- Top bar ----
    st.markdown(
        f"<div class='tbar'><div class='tbar-l'>BANKERS ALGORITHM FOR DEADLOCK AVOIDANCE"
        f"<span class='tbar-tick'>// simulation</span></div>"
        f"<div class='pill {pill_cls}'><span class='dot'></span>{pill_lab}</div></div>",
        unsafe_allow_html=True,
    )

    # ---- Command deck ----
    g_col, v_col, k_col = st.columns([1.05, 1.15, 0.8])
    with g_col:
        st.markdown("<div class='panel'><div class='panel-h'>Safety Gauge</div>"
                    + _gauge(g_kind, g_fin, nprocs, g_lab) + "</div>", unsafe_allow_html=True)
    with v_col:
        st.markdown("<div class='panel'><div class='panel-h'>Reserves Vault - locked / free</div>"
                    + _vault(total_alloc, available, rnames) + "</div>", unsafe_allow_html=True)
    with k_col:
        load_accent = "var(--destructive)" if load > 75 else "var(--primary)"
        st.markdown("<div class='panel'><div class='panel-h'>Holdings</div>"
                    + _kpi_chip("Accounts", nprocs, "var(--foreground)")
                    + _kpi_chip("Asset types", nres, "var(--foreground)")
                    + _kpi_chip("Free units", free_total, "var(--primary)")
                    + _kpi_chip("Utilisation", f"{load:.0f}%", load_accent)
                    + "</div>", unsafe_allow_html=True)

    # ---- Verdict ----
    _zone("01", "Audit Verdict", "Can every account settle its claims?")
    if result.ok:
        fc.Alert("The treasury is SOLVENT - a safe settlement order exists.", variant="success", title="SAFE STATE")
        st.markdown("<div class='ey' style='margin-top:8px;'>Safe settlement order</div>", unsafe_allow_html=True)
        st.markdown(_flow(result.safe_sequence), unsafe_allow_html=True)
    else:
        fc.Alert("No safe settlement order exists - granting risks deadlock.", variant="error", title="UNSAFE STATE")
    st.markdown("<div class='ey' style='margin-top:12px;'>Need matrix - outstanding claims (Max - Allocation)</div>",
                unsafe_allow_html=True)
    st.markdown(_heat_matrix(result.need_matrix, rnames, pnames), unsafe_allow_html=True)

    # ---- Time-stepped simulation (safe) ----
    if result.ok and result.safe_sequence:
        _zone("02", "Time-Stepped Simulation", "Scrub the timeline or play it to watch the balance grow")
        steps = _build_step_trace(available, allocation, result.need_matrix, result.safe_sequence)
        n = len(steps)

        sc1, sc2, sc3 = st.columns([2.2, 1.5, 1])
        with sc1:
            k = st.slider("Time step (t) - scrub manually", 0, n, n, key="tstep")
        with sc2:
            speed = st.slider("Seconds per step (slower = bigger)", 0.2, 2.5, 0.6, 0.1, key="tspeed")
        with sc3:
            st.markdown("<div class='ey' style='margin-bottom:6px;'>&nbsp;</div>", unsafe_allow_html=True)
            play = fc.Button("Play", icon="refresh", key="play_sim")

        slot = st.empty()

        def _render(kk: int) -> None:
            work = steps[kk - 1]["Work (after)"] if kk > 0 else steps[0]["Work (before)"]
            settled = [steps[i]["Process"] for i in range(kk)]
            settled_html = _flow(settled) if settled else "<div class='ey'>no account settled yet</div>"
            html = (
                _timeline_axis(n, kk)
                + f"<div class='clock'>t = {kk} / {n}&nbsp;&nbsp;|&nbsp;&nbsp;available balance "
                + f"<span class='balance'>{work}</span></div>"
                + "<div class='ey' style='margin-top:8px;'>settled by now</div>" + settled_html
                + "<div class='ey' style='margin-top:10px;'>ledger</div>" + _ledger_rows(steps, kk)
            )
            slot.markdown(html, unsafe_allow_html=True)

        if play:
            for kk in range(0, n + 1):
                _render(kk)
                time.sleep(float(speed))
        else:
            _render(k)

        with fc.Accordion("Raw step table", icon="list"):
            st.dataframe(
                pd.DataFrame([
                    {"t": f"{s['Step'] - 1}->{s['Step']}", "Process": s["Process"],
                     "Work before": str(s["Work (before)"]), "Need": str(s["Need"]),
                     "Releases": str(s["Releases (Alloc)"]), "Work after": str(s["Work (after)"])}
                    for s in steps]),
                use_container_width=True, hide_index=True)

    # ---- Deadlock diagnosis (unsafe) ----
    if not result.ok:
        _zone("02", "Deadlock Diagnosis", "Who can still settle, and which assets lock the rest")
        order, blocked, work_final = _deadlock_analysis(available, allocation, result.need_matrix)
        n = len(result.need_matrix)
        st.markdown(f"<div class='ey'>Recoverable - {len(order)}/{n} accounts can settle</div>", unsafe_allow_html=True)
        if order:
            st.markdown(_flow([pnames[p] for p in order]), unsafe_allow_html=True)
        else:
            fc.Alert("No account can even start - holdings never cover any claim.", variant="warning")
        st.markdown(f"<div class='wall'>DEADLOCK WALL - {len(blocked)} ACCOUNT(S) CAN NEVER SETTLE</div>",
                    unsafe_allow_html=True)
        st.markdown(_flow([pnames[p] for p in blocked], bad=True), unsafe_allow_html=True)
        st.markdown("<div class='ey' style='margin-top:10px;'>Shortfall - claim vs recoverable balance "
                    "(red = exceeds balance)</div>", unsafe_allow_html=True)
        st.markdown(_deficit_table(blocked, result.need_matrix, work_final, rnames, pnames), unsafe_allow_html=True)

    # ---- Request terminal ----
    _zone("03", "Request Terminal", "Simulate an account drawing extra instances right now")
    rq = sim.get("req_default")
    default_pid = int(rq[0]) if rq and rq[0] < nprocs else 0
    rc1, rc2 = st.columns([1, 3])
    with rc1:
        selected_p = st.selectbox("Requesting account", range(nprocs), index=default_pid,
                                  format_func=lambda x: f"P{x}", key="req_proc")
    with rc2:
        st.markdown("<div class='ey'>Requested instances</div>", unsafe_allow_html=True)
        req_cols = st.columns(nres)
        request_vector: List[int] = []
        for i, c in enumerate(req_cols):
            dv = int(rq[1][i]) if rq and i < len(rq[1]) else 0
            request_vector.append(
                c.number_input(f"Req {rnames[i]}", min_value=0, value=dv, step=1, key=f"req_{i}"))

    if fc.Button("Check request validity", icon="search", key="check_req"):
        with fc.Spinner("Vetting the draw..."):
            time.sleep(0.45)
        st.session_state.request = {
            "result": bank.check_request(state=state, p_id=selected_p, request_vector=request_vector),
            "p_id": selected_p,
        }

    req_state = st.session_state.request
    if req_state is not None:
        rr = req_state["result"]
        pid = req_state["p_id"]
        status = rr.get("status")
        if status == "Approved":
            fc.Alert(f"The draw can be safely granted to P{pid}.", variant="success", title="APPROVED")
            st.markdown("<div class='ey' style='margin-top:8px;'>New safe settlement order</div>", unsafe_allow_html=True)
            st.markdown(_flow(rr["safe_sequence"]), unsafe_allow_html=True)
            st.markdown("<div class='ey' style='margin-top:10px;'>New available vector</div>", unsafe_allow_html=True)
            st.markdown(_heat_matrix([rr["new_available"]], rnames, ["Avail"]), unsafe_allow_html=True)
            d1, d2 = st.columns(2)
            with d1:
                st.markdown("<div class='ey'>New allocation</div>", unsafe_allow_html=True)
                st.markdown(_heat_matrix(rr["new_allocation"], rnames, pnames), unsafe_allow_html=True)
            with d2:
                st.markdown("<div class='ey'>New need</div>", unsafe_allow_html=True)
                st.markdown(_heat_matrix(rr["new_need"], rnames, pnames), unsafe_allow_html=True)
        elif status == "Wait":
            fc.Alert(rr["reason"], variant="warning", title="WAIT")
        else:
            fc.Alert(rr["reason"], variant="error", title="REJECTED")

    fc.Separator()
    if fc.Button("Back to setup", icon="arrow-right", key="back_setup"):
        st.session_state.page = "setup"
        st.rerun()


# --------------------------------------------------------------------------- #
#  App entry                                                                    #
# --------------------------------------------------------------------------- #
def run_app() -> None:
    st.set_page_config(page_title="BANKERS ALGORITHM FOR DEADLOCK AVOIDANCE", layout="wide")
    fc.theme.apply(
        preset="carbon-sage", base="light",
        font_sans="DM Sans", font_mono="JetBrains Mono",
        font_link=FONT_LINK, radius="md",
    )
    _inject_extra_css()

    st.session_state.setdefault("page", "setup")
    st.session_state.setdefault("sim", None)
    st.session_state.setdefault("request", None)
    st.session_state.setdefault("_seed", 0)
    st.session_state.setdefault("_applied", None)
    st.session_state.setdefault("_cfg", PRESETS[next(iter(PRESETS))])

    page = st.session_state.page
    sim_ready = st.session_state.sim is not None

    active_key = "nav_setup" if page == "setup" else "nav_sim"
    with fc.Sidebar(title="BANKERS ALGORITHM FOR DEADLOCK AVOIDANCE"):
        st.markdown("<div class='ey'>Navigation</div>", unsafe_allow_html=True)
        if st.button("Setup", key="nav_setup", use_container_width=True):
            st.session_state.page = "setup"
            st.rerun()
        if st.button("Simulation", key="nav_sim", use_container_width=True, disabled=not sim_ready):
            st.session_state.page = "simulation"
            st.rerun()
        # Highlight the active page (sage tint, higher specificity than the base rule).
        st.markdown(
            "<style>section[data-testid='stSidebar'] div.st-key-" + active_key + " button{"
            "background: color-mix(in srgb, var(--primary) 26%, transparent) !important;"
            "border-color: color-mix(in srgb, var(--primary) 55%, transparent) !important;"
            "color: #ffffff !important; font-weight: 700 !important;}</style>",
            unsafe_allow_html=True,
        )
        fc.Separator()
        st.markdown(
            "<div style='color:#ffffff; font-family:var(--font-sans); font-size:12px; line-height:1.45;'>"
            "Configure inputs on Setup, then run the analysis to open the Simulation.</div>",
            unsafe_allow_html=True,
        )

    if page == "setup":
        _render_setup()
    else:
        _render_simulation()
