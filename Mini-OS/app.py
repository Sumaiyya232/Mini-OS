import random
import time
import os
import subprocess
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from scheduler import Process, schedule


LOCAL_HOST_ACTIONS = os.name == "nt"

st.set_page_config(page_title="mini OS scheduler", page_icon="🌷", layout="wide")

st.markdown("""
<style>
.stApp { background:#f8f7f3; color:#20242f; }
header[data-testid="stHeader"] { background:#f8f7f3; height:0; min-height:0; }
.block-container { max-width:1500px; width:100%; padding-top:1.6rem; padding-bottom:2rem; }
.brand-row { display:flex; align-items:center; justify-content:space-between; margin:0 0 1rem 0; min-height:50px; }
.brand { font-family:Georgia,'Times New Roman',serif; font-size:34px; line-height:44px;
         white-space:nowrap; font-style:italic; color:#363747; }
.spark { color:#7780bc; font-size:26px; margin-left:8px; }
.brand-art { font-family:Arial,sans-serif; font-size:18px; font-style:normal; margin-left:12px;
             letter-spacing:5px; vertical-align:4px; }
.top-controls { display:flex; gap:8px; align-items:center; }
.panel { background:white; border:1px solid #e6e6e7; border-radius:16px; padding:16px 18px;
          box-shadow:0 3px 14px rgba(52,54,69,.025); margin-bottom:14px;
          width:100%; overflow:hidden; }
.timeline-panel { background:linear-gradient(145deg,#fff 70%,#f7f5fc); }
.metric-card { background:linear-gradient(145deg,#fff,#faf9fd); border:1px solid #eeebf4;
               border-radius:14px; padding:12px 14px; min-height:95px; margin-bottom:9px; }
.metric-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:2px 9px; }
.metric-card .metric-icon { font-size:18px; margin-bottom:5px; }
.metric-card .metric-name { color:#85869a; font-size:11px; font-weight:750;
                            letter-spacing:.08em; text-transform:uppercase; }
.metric-card .metric-number { color:#393a4b; font-size:23px; font-weight:750; padding-top:2px; }
.timeline-caption { color:#898a9a; font-size:12px; margin-top:-3px; margin-bottom:8px; }
.process-state { display:inline-block; padding:3px 8px; border-radius:999px;
                 background:#f0eff7; color:#65658a; font-size:11px; }
.status-card { min-height:130px; padding:17px 18px; border:1px solid #eeebf3; border-radius:16px;
               background:linear-gradient(140deg,#fff,#f8f7fc); }
.status-card-top { color:#9798aa; font-size:11px; font-weight:800; letter-spacing:.14em; }
.status-card-icon { font-size:25px; margin:9px 0 2px; }
.status-card-main { color:#3e4051; font-size:19px; font-weight:750; }
.status-card-note { color:#8a8b9b; font-size:12px; margin-top:4px; }
.panel-label { color:#9a9caf; font-size:11px; font-weight:800; letter-spacing:.16em;
               text-transform:uppercase; margin-bottom:10px; }
.algo-name { font-family:Georgia,'Times New Roman',serif; font-size:24px; font-style:italic;
             color:#363747; margin-right:10px; }
.algo-note { color:#71758a; padding-top:5px; }
.queue-chip { display:inline-block; background:#eef0fa; color:#555d83; border:1px solid #dfe2f1;
              border-radius:999px; padding:7px 12px; margin:3px 5px 3px 0; font-weight:650; }
.cpu-running { color:#4f6f58; }.cpu-idle { color:#999ca6; }
.resting { min-height:92px; display:flex; flex-direction:column; align-items:center;
           justify-content:center; color:#a1a4b1; }
.cloud { font-size:30px; color:#ccd8ef; }
div[data-testid="stMetric"] { background:#fafafa; border:1px solid #efeff0; border-radius:12px; padding:12px; }
.metric-card { transition:transform .18s ease, box-shadow .18s ease; }
.metric-card:hover { transform:translateY(-2px); box-shadow:0 7px 18px rgba(90,82,125,.09); }
div[data-testid="stPlotlyChart"] { background:#fff; border:1px solid #efedf4; border-radius:14px;
                                  padding:8px 8px 0; }
div[data-testid="stDataFrame"] { background:#fff; border:1px solid #efedf4;
                                 border-radius:14px; padding:4px; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-color:#e8e4ef !important;
                                                  border-radius:16px !important; }
div[data-testid="stButton"] button { border-radius:12px; transition:transform .15s ease; }
div[data-testid="stButton"] button:hover { transform:translateY(-1px); border-color:#cbc9e5; color:#565b8f; }
div[data-testid="stHorizontalBlock"] { gap:.65rem; }
.stTabs [data-baseweb="tab-list"] { gap:4px; }
.stTabs [data-baseweb="tab"] { background:#f7f7f8; border:1px solid #ededf0; border-radius:999px;
                             padding:7px 15px; color:#5e6273; }
.stTabs [aria-selected="true"] { background:#edf0fc !important; border-color:#d9def3 !important; color:#3f4e86 !important; }
div[data-testid="stTabs"] { background:#fff; border:1px solid #efedf4; border-radius:14px; padding:10px 12px; }
@media (max-width: 900px) {
  .block-container { max-width:100%; padding-left:.8rem; padding-right:.8rem; }
  .brand { font-size:28px; }
  .brand-art { display:none; }
  .metric-grid { grid-template-columns:1fr; }
  div[data-testid="stHorizontalBlock"] { flex-wrap:wrap; }
  div[data-testid="column"] { width:100% !important; flex:1 1 100% !important; }
}
</style>
""", unsafe_allow_html=True)


ALGORITHM_MAP = {
    "FCFS": "FCFS",
    "SJF": "SJF (Non-preemptive)",
    "SRTF": "SRTF",
    "Priority": "Priority (Non-preemptive)",
    "Priority preemptive": "Priority (Preemptive)",
}
ALGO_DESCRIPTIONS = {
    "FCFS": "First Come, First Served. The earliest arrival goes first.",
    "SJF": "Shortest Job First, without interrupting the running process.",
    "SRTF": "The process with the smallest remaining burst can preempt others.",
    "Priority": "The highest priority process runs first; smaller numbers are higher.",
    "Priority preemptive": "A newly arrived higher-priority process can interrupt the CPU.",
}


def default_processes():
    return [
        Process("VS Code", 0, 7, 3, 0),
        Process("Chrome", 2, 3, 1, 1),
        Process("Spotify", 3, 1, 2, 2),
        Process("Copilot", 4, 2, 4, 3),
    ]


if "processes" not in st.session_state:
    st.session_state.processes = default_processes()
if "status" not in st.session_state:
    st.session_state.status = "STOPPED"
if "sim_time" not in st.session_state:
    st.session_state.sim_time = 0
if "live_generation" not in st.session_state:
    st.session_state.live_generation = False
if "live_next_time" not in st.session_state:
    st.session_state.live_next_time = 3


def gantt_chart(result, display_time, show_cursor):
    visible = result.gantt
    palette = ["#858cc1", "#d79ba6", "#78a0b4", "#d4b06e", "#82a18d", "#a28aac", "#c08f73", "#8198c7"]
    names = [r.pid for r in result.results]
    colors = {name: palette[i % len(palette)] for i, name in enumerate(names)}
    fig = go.Figure()
    for seg in visible:
        end = seg.end
        if seg.pid is None:
            fig.add_trace(go.Bar(
                x=[end - seg.start], y=["CPU"], base=[seg.start], orientation="h",
                marker=dict(color="#ecece8", pattern_shape="x"),
                customdata=[[seg.start, end]],
                hovertemplate="CPU idle · %{customdata[0]}–%{customdata[1]}<extra></extra>",
                showlegend=False,
            ))
        else:
            fig.add_trace(go.Bar(
                x=[end - seg.start], y=["CPU"], base=[seg.start], orientation="h",
                marker=dict(color=colors[seg.pid], line=dict(color="#fff", width=1)),
                customdata=[[seg.pid, seg.start, end]],
                text=[seg.pid], textposition="inside", insidetextanchor="middle",
                hovertemplate="%{customdata[0]}<br>%{customdata[1]}-%{customdata[2]}<extra></extra>",
                showlegend=False,
            ))
    fig.update_layout(
        height=205, barmode="overlay", margin=dict(l=10, r=10, t=12, b=40),
        plot_bgcolor="white", paper_bgcolor="white",
        xaxis=dict(title="Simulation time (units)", gridcolor="#eeeeec", zeroline=False,
                   range=[0, max(result.completion_time, 1)]),
        yaxis=dict(showticklabels=False),
        font=dict(color="#5d6070"),
    )
    fig.update_xaxes(tickmode="linear", dtick=max(1, int(max(result.completion_time, 1) / 10)))
    if show_cursor:
        fig.add_vline(x=display_time, line_color="#575d92", line_width=2, line_dash="dot")
    return fig


# Header and main controls
st.markdown('<div class="brand-row"><div class="brand">mini OS scheduler'
            '<span class="spark">✦</span><span class="brand-art">☁️ 🌷</span></div></div>',
            unsafe_allow_html=True)
if not LOCAL_HOST_ACTIONS:
    st.info(
        "Hosted mode: scheduling is simulated. A cloud server cannot open apps/files "
        "on your personal computer. Run the app locally on Windows to use those actions."
    )

top1, top2, top3, top4, top5, top6 = st.columns([1.8, 1.25, .7, .85, 1.15, .85])
with top1:
    algorithm_display = st.selectbox("Algorithm", list(ALGORITHM_MAP), label_visibility="collapsed")
algorithm = ALGORITHM_MAP[algorithm_display]
with top2:
    speed = st.selectbox("Speed", [0.5, 1.0, 2.0, 5.0], index=1, format_func=lambda x: f"{x:g}x",
                         label_visibility="collapsed")
with top3:
    if st.button("Pause", use_container_width=True, key="top_pause"):
        st.session_state.status = "PAUSED"
with top4:
    if st.button("Demo set", use_container_width=True, key="top_demo"):
        st.session_state.processes = default_processes()
        st.session_state.status = "STOPPED"
        st.session_state.sim_time = 0
        st.rerun()
with top5:
    if st.button("Watch live processes", use_container_width=True, key="top_watch_live"):
        st.session_state.live_generation = not st.session_state.live_generation
        st.session_state.status = "RUNNING"
        st.session_state.live_next_time = st.session_state.sim_time + 3
        st.session_state.last_wall_time = time.time()
        st.rerun()
with top6:
    if st.button("Reset", use_container_width=True, key="top_reset"):
        st.session_state.status = "STOPPED"
        st.session_state.live_generation = False
        st.session_state.sim_time = 0
        st.rerun()

st.markdown(f'<div style="text-align:right;color:#9a9ca8;margin:0 0 12px 0;">'
            f'time {int(st.session_state.sim_time)}</div>', unsafe_allow_html=True)

# Algorithm explanation
a1, a2 = st.columns([1.2, 4])
with a1:
    st.markdown(f'<span class="algo-name">{algorithm_display}</span>', unsafe_allow_html=True)
    if algorithm == "FCFS":
        st.caption("never interrupts")
    elif "Preemptive" in algorithm or algorithm == "SRTF":
        st.caption("preemptive")
    else:
        st.caption("scheduling policy")
with a2:
    st.markdown(f'<span class="algo-note">{ALGO_DESCRIPTIONS[algorithm_display]}</span>', unsafe_allow_html=True)

# New process card
st.markdown('<div class="panel-label">New live process</div>', unsafe_allow_html=True)
website_tab, app_tab, open_tab, new_file_tab, new_folder_tab = st.tabs(
    ["Website", "App", "Open file", "New file", "New folder"]
)

def add_live_process(name, burst, priority, arrives=0):
    if not name:
        st.warning("Enter a process name.")
        return
    if name in {p.pid for p in st.session_state.processes}:
        st.warning("A process with that name is already in the workload.")
        return
    st.session_state.processes.append(
        Process(name, int(arrives) + int(st.session_state.sim_time), int(burst),
                int(priority), len(st.session_state.processes))
    )
    st.session_state.status = "STOPPED"

with website_tab:
    website = st.text_input("Website URL", value="https://google.com",
                            placeholder="google.com or https://youtube.com")
    if st.session_state.get("website_to_open"):
        st.link_button("Open submitted website", st.session_state.website_to_open)
    b1, b2, b3 = st.columns(3)
    burst = b1.number_input("Website burst", min_value=1, max_value=100, value=3)
    priority = b2.number_input("Website priority", min_value=1, max_value=10, value=3)
    arrives = b3.number_input("Website arrives in", min_value=0, max_value=1000, value=0)
    if st.button("Open and submit", use_container_width=True, key="website_submit"):
        url = website.strip()
        if url:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            st.session_state.website_to_open = url
            add_live_process(url, burst, priority, arrives)
            st.success(f"Added {url} to the workload. Use the link above to open it.")
            st.rerun()

with app_tab:
    app_name = st.text_input("App name or command", value="notepad")
    if not LOCAL_HOST_ACTIONS:
        st.caption("Launching desktop apps is available only when running locally on Windows.")
    b1, b2, b3 = st.columns(3)
    burst = b1.number_input("App burst", min_value=1, max_value=100, value=3)
    priority = b2.number_input("App priority", min_value=1, max_value=10, value=3)
    arrives = b3.number_input("App arrives in", min_value=0, max_value=1000, value=0)
    if st.button("Launch and submit", use_container_width=True, key="app_submit"):
        command = app_name.strip()
        if command:
            try:
                if LOCAL_HOST_ACTIONS:
                    subprocess.Popen([command])
                add_live_process(command, burst, priority, arrives)
                message = (f"Launched {command}" if LOCAL_HOST_ACTIONS
                           else f"Added {command} to the simulated workload; hosted apps cannot launch on your PC.")
                st.success(message)
                st.rerun()
            except OSError as exc:
                st.error(f"Could not launch {command}: {exc}")

with open_tab:
    if not LOCAL_HOST_ACTIONS:
        st.info("Opening a file from your PC is available only when running the app locally.")
    file_path = st.text_input(
        "File or folder path",
        value=str(Path.home() / "Desktop") if LOCAL_HOST_ACTIONS else "",
        placeholder="Available when running locally on Windows",
    )
    b1, b2, b3 = st.columns(3)
    burst = b1.number_input("Open burst", min_value=1, max_value=100, value=2)
    priority = b2.number_input("Open priority", min_value=1, max_value=10, value=3)
    arrives = b3.number_input("Open arrives in", min_value=0, max_value=1000, value=0)
    if st.button("Open and submit", use_container_width=True, key="open_submit",
                 disabled=not LOCAL_HOST_ACTIONS):
        path = Path(file_path).expanduser()
        if path.exists():
            os.startfile(str(path))
            add_live_process(path.name or str(path), burst, priority, arrives)
            st.success(f"Opened {path}")
            st.rerun()
        else:
            st.error(f"Path does not exist: {path}")

with new_file_tab:
    desktop = Path.home() / "Desktop" if LOCAL_HOST_ACTIONS else Path(".")
    if not LOCAL_HOST_ACTIONS:
        st.info("Creating a file on your PC is available only when running the app locally.")
    file_path = st.text_input("New file path",
                              value=str(desktop / "schedOS-note.txt"))
    content = st.text_area("File contents", value="Created by mini OS scheduler.")
    b1, b2, b3 = st.columns(3)
    burst = b1.number_input("File burst", min_value=1, max_value=100, value=2)
    priority = b2.number_input("File priority", min_value=1, max_value=10, value=3)
    arrives = b3.number_input("File arrives in", min_value=0, max_value=1000, value=0)
    if st.button("Create and submit", use_container_width=True, key="new_file_submit",
                 disabled=not LOCAL_HOST_ACTIONS):
        path = Path(file_path).expanduser()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            add_live_process(path.name, burst, priority, arrives)
            st.success(f"Created {path}")
            st.rerun()
        except OSError as exc:
            st.error(f"Could not create file: {exc}")

with new_folder_tab:
    desktop = Path.home() / "Desktop" if LOCAL_HOST_ACTIONS else Path(".")
    if not LOCAL_HOST_ACTIONS:
        st.info("Creating a folder on your PC is available only when running the app locally.")
    folder_path = st.text_input("New folder path",
                                value=str(desktop / "schedOS-folder"))
    b1, b2, b3 = st.columns(3)
    burst = b1.number_input("Folder burst", min_value=1, max_value=100, value=2)
    priority = b2.number_input("Folder priority", min_value=1, max_value=10, value=3)
    arrives = b3.number_input("Folder arrives in", min_value=0, max_value=1000, value=0)
    if st.button("Create and submit", use_container_width=True, key="new_folder_submit",
                 disabled=not LOCAL_HOST_ACTIONS):
        path = Path(folder_path).expanduser()
        try:
            path.mkdir(parents=True, exist_ok=False)
            add_live_process(path.name, burst, priority, arrives)
            st.success(f"Created folder {path}")
            st.rerun()
        except FileExistsError:
            st.error(f"Folder already exists: {path}")
        except OSError as exc:
            st.error(f"Could not create folder: {exc}")
try:
    result = schedule(st.session_state.processes, algorithm)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

if st.session_state.status == "RUNNING":
    now = time.time()
    elapsed = now - st.session_state.get("last_wall_time", now)
    st.session_state.last_wall_time = now
    st.session_state.sim_time += elapsed * float(speed)
    if (st.session_state.live_generation
            and st.session_state.sim_time >= st.session_state.live_next_time):
        live_names = ["Teams", "Chrome", "Explorer", "Terminal", "Spotify", "VS Code", "Notion", "Copilot"]
        name = random.choice(live_names)
        while name in {p.pid for p in st.session_state.processes}:
            name = random.choice(live_names)
        st.session_state.processes.append(
            Process(name, int(st.session_state.sim_time), random.randint(1, 6),
                    random.randint(1, 5), len(st.session_state.processes))
        )
        st.session_state.live_next_time = st.session_state.sim_time + random.randint(2, 5)
    if not st.session_state.live_generation and st.session_state.sim_time >= result.completion_time:
        st.session_state.sim_time = result.completion_time
        st.session_state.status = "COMPLETED"

live_time = float(st.session_state.sim_time)
is_preview = st.session_state.status == "STOPPED"

# CPU and queue
c1, c2 = st.columns([1, 1])
with c1:
    active = (next((s for s in result.gantt if s.start <= live_time < s.end), None)
              if not is_preview else None)
    if active and active.pid:
        p = next(p for p in st.session_state.processes if p.pid == active.pid)
        elapsed_before = sum(s.duration for s in result.gantt
                             if s.pid == active.pid and s.end <= active.start)
        remaining = max(0, p.burst - elapsed_before - int(live_time - active.start))
        cpu_card = (
            '<div class="status-card"><div class="status-card-top">CPU · RUNNING</div>'
            '<div class="status-card-icon">⚙️</div>'
            f'<div class="status-card-main">{escape(active.pid)}</div>'
            f'<div class="status-card-note">{remaining} burst units remaining</div></div>'
        )
    else:
        next_pid = result.gantt[0].pid if result.gantt else None
        if is_preview and next_pid:
            cpu_card = (
                '<div class="status-card"><div class="status-card-top">CPU · SCHEDULE PREVIEW</div>'
                '<div class="status-card-icon">☁️</div>'
                f'<div class="status-card-main">{escape(next_pid)} is next</div>'
                '<div class="status-card-note">Start playback to watch the CPU run</div></div>'
            )
        else:
            cpu_card = (
                '<div class="status-card"><div class="status-card-top">CPU · IDLE</div>'
                '<div class="status-card-icon">☁️</div>'
                '<div class="status-card-main">Taking a tiny break</div>'
                '<div class="status-card-note">No process is using the simulated CPU</div></div>'
            )
    st.markdown(cpu_card, unsafe_allow_html=True)

with c2:
    completed = {r.pid for r in result.results if r.completion is not None and r.completion <= live_time}
    active_pid = active.pid if active else None
    ready = [p.pid for p in st.session_state.processes
             if p.arrival <= live_time and p.pid not in completed and p.pid != active_pid]
    if ready:
        queue_items = "".join(f'<span class="queue-chip">{escape(name)}</span>' for name in ready)
        queue_note = "Waiting in the ready queue"
    else:
        queue_items = '<span class="status-card-note">The queue is empty for now</span>'
        queue_note = "Nothing waiting"
    st.markdown(
        '<div class="status-card"><div class="status-card-top">READY QUEUE · NEXT UP FIRST</div>'
        '<div class="status-card-icon">🧺</div>'
        f'<div style="min-height:34px;">{queue_items}</div>'
        f'<div class="status-card-note">{queue_note}</div></div>',
        unsafe_allow_html=True,
    )

# Gantt
st.markdown('<div class="panel-label">CPU timeline</div>', unsafe_allow_html=True)
palette = ["#858cc1", "#d79ba6", "#78a0b4", "#d4b06e", "#82a18d", "#a28aac", "#c08f73", "#8198c7"]
legend = []
for index, process in enumerate(st.session_state.processes):
    color = palette[index % len(palette)]
    safe_name = escape(process.pid)
    legend.append(f'<span style="display:inline-flex;align-items:center;margin:0 12px 6px 0;'
                  f'color:#65677b;font-size:12px;"><span style="display:inline-block;width:10px;height:10px;'
                  f'border-radius:3px;background:{color};margin-right:6px;"></span>{safe_name}</span>')
st.markdown("".join(legend), unsafe_allow_html=True)
timeline_caption = ("Full scheduler output · timeline preview before starting."
                    if is_preview else "Full scheduler output · dotted line marks simulated time.")
st.markdown(f'<div class="timeline-caption">{timeline_caption}</div>', unsafe_allow_html=True)
st.plotly_chart(gantt_chart(result, live_time, not is_preview), use_container_width=True)

# Live process table and metrics
m1, m2 = st.columns([1.55, 1])
with m1:
    st.markdown('<div class="panel-label">Live process manager</div>', unsafe_allow_html=True)
    rows = []
    for p in st.session_state.processes:
        rr = next(r for r in result.results if r.pid == p.pid)
        if rr.completion is not None and rr.completion <= live_time:
            state = "Completed"
        elif p.pid == (active.pid if active else None):
            state = "Running"
        elif p.arrival <= live_time:
            state = "Ready"
        else:
            state = "Waiting"
        used = sum(
            max(0, min(segment.end, live_time) - segment.start)
            for segment in result.gantt
            if segment.pid == p.pid and segment.start < live_time
        )
        remaining = max(0, p.burst - used)
        rows.append({"Process": p.pid, "Arrives": p.arrival, "Burst": p.burst,
                     "Remaining": remaining, "Priority": p.priority, "State": state})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

with m2:
    st.markdown('<div class="panel-label">Metrics</div>', unsafe_allow_html=True)
    completed_rows = (result.results if is_preview else [
        r for r in result.results if r.completion is not None and r.completion <= live_time
    ])
    if is_preview:
        utilization = result.cpu_utilization
        metric_state = "planned"
    else:
        busy = sum(max(0, min(s.end, live_time) - s.start)
                   for s in result.gantt if s.pid is not None and s.start < live_time)
        elapsed = max(live_time - min(p.arrival for p in st.session_state.processes), 0)
        utilization = busy / elapsed * 100 if elapsed > 0 else 0
        metric_state = "live" if st.session_state.status != "COMPLETED" else "final"

    def metric_card(icon, label, value):
        return (f'<div class="metric-card"><div class="metric-icon">{icon}</div>'
                f'<div class="metric-name">{label} · {metric_state}</div>'
                f'<div class="metric-number">{value}</div></div>')

    count_text = f"{len(completed_rows)} / {len(result.results)}"
    waiting = (f"{sum(r.waiting for r in completed_rows) / len(completed_rows):.2f}"
               if completed_rows else "—")
    turnaround = (f"{sum(r.turnaround for r in completed_rows) / len(completed_rows):.2f}"
                  if completed_rows else "—")
    response = (f"{sum(r.response for r in completed_rows) / len(completed_rows):.2f}"
                if completed_rows else "—")
    metrics_html = (
        '<div class="metric-grid">'
        + metric_card("🌱", "Completed", count_text)
        + metric_card("⚡", "CPU busy", f"{utilization:.1f}%")
        + metric_card("⏳", "Avg waiting", waiting)
        + metric_card("🌸", "Avg turnaround", turnaround)
        + metric_card("💬", "Avg response", response)
        + "</div>"
    )
    st.markdown(metrics_html, unsafe_allow_html=True)

# Comparison
st.markdown('<div class="panel-label">Algorithm comparison</div>', unsafe_allow_html=True)
rows = []
for display_name, engine_name in ALGORITHM_MAP.items():
    try:
        compared = schedule(st.session_state.processes, engine_name)
        rows.append({
            "Algorithm": display_name,
            "Avg waiting": round(compared.average_waiting, 2),
            "Avg turnaround": round(compared.average_turnaround, 2),
            "Avg response": round(compared.average_response, 2),
            "CPU utilization": round(compared.cpu_utilization, 2),
        })
    except ValueError:
        pass
comparison = pd.DataFrame(rows)
st.dataframe(comparison, use_container_width=True, hide_index=True)

if st.session_state.status == "RUNNING":
    time.sleep(max(0.05, 0.20 / float(speed)))
    st.rerun()
