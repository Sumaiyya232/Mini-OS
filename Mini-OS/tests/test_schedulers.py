import pytest

from scheduler.engine import schedule
from scheduler.models import Process


def workload():
    return [
        Process("P1", 0, 7, 3, 0),
        Process("P2", 2, 3, 1, 1),
        Process("P3", 3, 1, 2, 2),
        Process("P4", 4, 2, 4, 3),
    ]


@pytest.mark.parametrize("algorithm", [
    "FCFS",
    "SJF (Non-preemptive)",
    "SRTF",
    "Priority (Non-preemptive)",
    "Priority (Preemptive)",
])
def test_basic_metrics_and_burst_usage(algorithm):
    processes = workload()
    result = schedule(processes, algorithm)
    assert len(result.results) == 4
    for process in result.results:
        assert process.completion >= process.arrival
        assert process.turnaround == process.completion - process.arrival
        assert process.waiting == process.turnaround - process.burst
        assert process.response == process.first_start - process.arrival
    busy = sum(seg.duration for seg in result.gantt if seg.pid is not None)
    assert busy == sum(p.burst for p in processes)
    assert 0 <= result.cpu_utilization <= 100


def test_idle_gap():
    result = schedule([Process("P1", 0, 2, 1, 0), Process("P2", 5, 1, 1, 1)], "FCFS")
    idle = [seg for seg in result.gantt if seg.pid is None]
    assert idle[0].start == 2
    assert idle[0].end == 5


def test_srtf_preempts_for_short_arrival():
    processes = [Process("P1", 0, 8, 1, 0), Process("P2", 2, 2, 1, 1)]
    result = schedule(processes, "SRTF")
    cpu_pids = [seg.pid for seg in result.gantt if seg.pid is not None]
    assert cpu_pids[:2] == ["P1", "P2"]


def test_preemptive_priority():
    processes = [Process("P1", 0, 5, 3, 0), Process("P2", 1, 2, 1, 1)]
    result = schedule(processes, "Priority (Preemptive)")
    running = [(seg.pid, seg.start, seg.end) for seg in result.gantt]
    assert any(pid == "P2" for pid, _, _ in running)
    assert next(seg for seg in result.gantt if seg.pid == "P2").start == 1


def test_deterministic_result():
    processes = workload()
    first = schedule(processes, "SRTF")
    second = schedule(processes, "SRTF")
    assert first.gantt == second.gantt
    assert first.results == second.results


def test_round_robin_is_not_an_available_algorithm():
    with pytest.raises(ValueError, match="Unknown algorithm"):
        schedule(workload(), "Round Robin")
