"""Build the intervals rendered by the personal, shared and group schedules."""

from collections import Counter
from dataclasses import asdict, dataclass, replace

from services.schedules.calendar_model import DAY_MINUTES, layout_blocks, minute
from services.schedules.schedule import DAY_ORDER, PERIOD_ORDER, PERIOD_TIMES


PERIOD_SPANS = tuple(PERIOD_TIMES[period].split("-") for period in PERIOD_ORDER)
PREVIOUS_PERIOD_END = {minute(start): minute(end)
                       for (_, end), (start, _) in zip(PERIOD_SPANS, PERIOD_SPANS[1:])}


@dataclass(frozen=True)
class CourseRun:
    start: int
    end: int
    course_id: str

    @property
    def time(self):
        return f"{PERIOD_SPANS[self.start][0]}–{PERIOD_SPANS[self.end - 1][1]}"


def course_runs(course, day):
    selected = set((course.get("course_time") or {}).get(day, ()))
    start = None
    for index, period in enumerate(PERIOD_ORDER):
        if period in selected:
            if start is None:
                start = index
        elif start is not None:
            yield CourseRun(start, index, course["course_id"])
            start = None
    if start is not None:
        yield CourseRun(start, len(PERIOD_ORDER), course["course_id"])


def timetable_view(courses):
    if courses is None:
        return None
    courses = [dict(course, display_times=[]) for course in courses]
    grid = {}
    for day in DAY_ORDER:
        runs = []
        for course in courses:
            for run in course_runs(course, day):
                runs.append(run)
                course["display_times"].append({"day": day, "start": run.start, "time": run.time})
        grid[day] = [dict(asdict(run), lane=lane, lanes=count, time=run.time)
                     for run, lane, count in layout_blocks(runs)]
    return {"courses": courses, "grid": grid, "has_weekend": any(grid[day] for day in DAY_ORDER[5:])}


def course_search_view(courses):
    return [
        dict(course, display_times=[{"day": day, "start": run.start, "time": run.time}
                                    for day in DAY_ORDER for run in course_runs(course, day)])
        for course in courses
    ]


def merge_consecutive_courses(blocks):
    """Keep separate courses with the same label when either timeslot is ambiguous."""
    counts = Counter((block.title, block.detail, block.start) for block in blocks if block.kind == "course")
    merged = []
    for block in sorted(blocks, key=lambda item: item.start):
        earlier_end = PREVIOUS_PERIOD_END.get(block.start)
        if block.kind == "course" and earlier_end is not None and counts[block.title, block.detail, block.start] == 1:
            matches = [index for index, other in enumerate(merged)
                       if (other.kind, other.title, other.detail, other.end)
                       == ("course", block.title, block.detail, earlier_end)]
            if len(matches) == 1:
                index = matches[0]
                merged[index] = replace(merged[index], end=block.end)
                continue
        merged.append(block)
    return merged


def week_window(days):
    timed = [block for blocks in days.values() for block in blocks
             if (block.start, block.end) != (0, DAY_MINUTES)]
    start = min((block.start // 60 * 60 for block in timed), default=420)
    finish = max(((block.end + 59) // 60 * 60 for block in timed), default=1380)
    return min(420, start), max(1380, finish)


def week_layout(days, start, finish, *, availability=False):
    result = {}
    for day, source in days.items():
        blocks = source if availability else merge_consecutive_courses(source)
        visible = [
            replace(block, start=max(block.start, start), end=min(block.end, finish))
            for block in blocks
            if (availability or (block.start, block.end) != (0, DAY_MINUTES))
            and block.start < finish and block.end > start
        ]
        result[str(day)] = [dict(asdict(block), lane=lane, lanes=count)
                            for block, lane, count in layout_blocks(visible)]
    return {"start": start, "finish": finish, "days": result}
