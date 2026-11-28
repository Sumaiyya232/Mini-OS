from typing import Iterable, Optional
from .models import Process, ProcessResult, GanttSegment, ScheduleResult


ALGORITHM_NAMES = [
    "FCFS",
    "SJF (Non-preemptive)",
    "SRTF",
    "Priority (Non-preemptive)",
    "Priority (Preemptive)",
]


def _validate(processes: Iterable[Process]) -> list[Process]:
    items = list(processes)
    if not items:
        raise ValueError("At least one process is required.")

    seen = set()
    validated = []
    for i, p in enumerate(items):
        pid = str(p.pid).strip()
        if not pid:
            raise ValueError("Process ID cannot be empty.")
        if pid in seen:
            raise ValueError(f"Duplicate process ID: {pid}")
        if p.arrival < 0:
            raise ValueError(f"{pid}: arrival time cannot be negative.")
        if p.burst <= 0:
            raise ValueError(f"{pid}: burst time must be greater than zero.")
        seen.add(pid)
        validated.append(Process(pid, p.arrival, p.burst, p.priority, p.input_order if p.input_order is not None else i))
    return validated


def _merge_segments(segments: list[GanttSegment]) -> list[GanttSegment]:
    merged: list[GanttSegment] = []
    for seg in segments:
        if seg.start == seg.end:
            continue
        if (merged and merged[-1].pid == seg.pid and merged[-1].end == seg.start
                and not seg.preemption and not merged[-1].preemption):
            merged[-1].end = seg.end
            merged[-1].preemption = merged[-1].preemption or seg.preemption
        else:
            merged.append(GanttSegment(seg.pid, seg.start, seg.end, seg.preemption))
    return merged


def _metrics(processes: list[Process], segments: list[GanttSegment],
             completions: dict[str, int], first_starts: dict[str, int]) -> ScheduleResult:
    segments = _merge_segments(segments)
    results = []
    idle_time = sum(s.duration for s in segments if s.pid is None)
    busy_time = sum(s.duration for s in segments if s.pid is not None)

    for p in sorted(processes, key=lambda x: x.input_order):
        completion = completions[p.pid]
        first_start = first_starts[p.pid]
        turnaround = completion - p.arrival
        waiting = turnaround - p.burst
        response = first_start - p.arrival
        results.append(ProcessResult(
            p.pid, p.arrival, p.burst, p.priority, p.input_order,
            completion, turnaround, waiting, response, first_start, 0,
        ))

    completion_time = max(completions.values()) if completions else 0
    start_time = min(p.arrival for p in processes)
    elapsed = completion_time - start_time
    utilization = (busy_time / elapsed * 100.0) if elapsed > 0 else 0.0
    n = len(results)
    return ScheduleResult(
        algorithm="",
        results=results,
        gantt=segments,
        completion_time=completion_time,
        idle_time=idle_time,
        cpu_utilization=utilization,
        average_turnaround=sum(r.turnaround for r in results) / n,
        average_waiting=sum(r.waiting for r in results) / n,
        average_response=sum(r.response for r in results) / n,
    )


def schedule(processes: Iterable[Process], algorithm: str) -> ScheduleResult:
    items = _validate(processes)
    algorithm = algorithm.strip()
    if algorithm not in ALGORITHM_NAMES:
        raise ValueError(f"Unknown algorithm: {algorithm}")

    if algorithm == "FCFS":
        out = _run_nonpreemptive(items, "fcfs")
    elif algorithm == "SJF (Non-preemptive)":
        out = _run_nonpreemptive(items, "sjf")
    elif algorithm == "SRTF":
        out = _run_preemptive(items, "srtf")
    elif algorithm == "Priority (Non-preemptive)":
        out = _run_nonpreemptive(items, "priority")
    elif algorithm == "Priority (Preemptive)":
        out = _run_preemptive(items, "priority")

    out.algorithm = algorithm
    return out


def _tie_key(p: Process) -> tuple:
    return (p.arrival, p.input_order)


def _run_nonpreemptive(processes: list[Process], policy: str) -> ScheduleResult:
    pending = {p.pid: p for p in processes}
    remaining = {p.pid: p.burst for p in processes}
    completions = {}
    first_starts = {}
    segments = []
    time = min(p.arrival for p in processes)

    while pending:
        ready = [p for p in pending.values() if p.arrival <= time]
        if not ready:
            next_time = min(p.arrival for p in pending.values() if p.arrival > time)
            segments.append(GanttSegment(None, time, next_time))
            time = next_time
            ready = [p for p in pending.values() if p.arrival <= time]

        if policy == "fcfs":
            chosen = min(ready, key=_tie_key)
        elif policy == "sjf":
            chosen = min(ready, key=lambda p: (p.burst, p.arrival, p.input_order))
        else:
            chosen = min(ready, key=lambda p: (p.priority, p.arrival, p.input_order))

        if chosen.pid not in first_starts:
            first_starts[chosen.pid] = time
        end = time + remaining[chosen.pid]
        segments.append(GanttSegment(chosen.pid, time, end))
        time = end
        completions[chosen.pid] = time
        del pending[chosen.pid]

    return _metrics(processes, segments, completions, first_starts)


def _run_preemptive(processes: list[Process], policy: str) -> ScheduleResult:
    remaining = {p.pid: p.burst for p in processes}
    completions = {}
    first_starts = {}
    segments = []
    time = min(p.arrival for p in processes)

    while len(completions) < len(processes):
        ready = [p for p in processes if p.arrival <= time and p.pid not in completions and remaining[p.pid] > 0]
        if not ready:
            next_arrival = min(p.arrival for p in processes if p.arrival > time and p.pid not in completions)
            segments.append(GanttSegment(None, time, next_arrival))
            time = next_arrival
            continue

        if policy == "srtf":
            chosen = min(ready, key=lambda p: (remaining[p.pid], p.arrival, p.input_order))
        else:
            chosen = min(ready, key=lambda p: (p.priority, p.arrival, p.input_order))

        if chosen.pid not in first_starts:
            first_starts[chosen.pid] = time

        next_arrival = min(
            [p.arrival for p in processes if p.arrival > time and p.pid not in completions],
            default=None,
        )
        preempting_arrivals = next_arrival if next_arrival is not None else time + remaining[chosen.pid] + 1
        run_end = time + remaining[chosen.pid]
        decision_end = min(run_end, preempting_arrivals)
        segments.append(GanttSegment(chosen.pid, time, decision_end))
        remaining[chosen.pid] -= decision_end - time
        time = decision_end

        if remaining[chosen.pid] == 0:
            completions[chosen.pid] = time

    return _metrics(processes, segments, completions, first_starts)


