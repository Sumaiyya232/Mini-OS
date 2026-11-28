from dataclasses import dataclass
from typing import Optional


@dataclass
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int = 0
    input_order: int = 0


@dataclass
class GanttSegment:
    pid: Optional[str]
    start: int
    end: int
    preemption: bool = False

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass
class ProcessResult:
    pid: str
    arrival: int
    burst: int
    priority: int
    input_order: int
    completion: Optional[int] = None
    turnaround: Optional[int] = None
    waiting: Optional[int] = None
    response: Optional[int] = None
    first_start: Optional[int] = None
    remaining: Optional[int] = None


@dataclass
class ScheduleResult:
    algorithm: str
    results: list[ProcessResult]
    gantt: list[GanttSegment]
    completion_time: int
    idle_time: int
    cpu_utilization: float
    average_turnaround: float
    average_waiting: float
    average_response: float
