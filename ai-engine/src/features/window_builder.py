"""
SentinelGuard Window Builder
Generates contiguous, aggregated time windows from event telemetry streams.
"""
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Generator
from .extractor import BehavioralFeatureExtractor
from .feature_schema import FEATURE_SCHEMA_VERSION


class WindowBuilder:

    def __init__(self, window_size_minutes: int = 15):
        if window_size_minutes < 1:
            raise ValueError("window size must be positive")
        self.window_size_minutes = window_size_minutes
        self.extractor = BehavioralFeatureExtractor(window_size_minutes=window_size_minutes)

    def slice_time_range(
        self,
        start_time: datetime,
        end_time: datetime
    ) -> List[tuple[datetime, datetime]]:
        """Slices a time range into aligned windows."""
        # Align start_time down to window boundary
        step = timedelta(minutes=self.window_size_minutes)
        origin = datetime(1970, 1, 1, tzinfo=start_time.tzinfo)
        current = start_time - (start_time - origin) % step

        windows = []
        while current < end_time:
            w_end = current + step
            windows.append((current, w_end))
            current = w_end
        return windows

    def build_windows_from_events(
        self,
        events: List[Dict[str, Any]],
        device_id: str,
        employee_id: str = None,
        start_time: datetime = None,
        end_time: datetime = None,
        *,
        include_empty: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Groups a list of events into time windows and extracts feature vectors.
        """
        if not events and (not start_time or not end_time):
            return []

        # Parse event timestamps
        parsed_events = []
        for ev in events:
            occurred_at = ev.get("occurred_at") or ev.get("occurredAt")
            if isinstance(occurred_at, str):
                try:
                    # Handle ISO format
                    dt = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
                except Exception:
                    continue
            elif isinstance(occurred_at, datetime):
                dt = occurred_at
            else:
                continue
            
            # Make sure timezone-naive UTC is treated consistently
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            parsed_events.append((dt, ev))

        parsed_events.sort(key=lambda x: x[0])

        # If time range not explicitly given, derive from events
        if not start_time:
            start_time = parsed_events[0][0] if parsed_events else datetime.now(timezone.utc).replace(tzinfo=None)
        elif start_time.tzinfo is not None:
            start_time = start_time.astimezone(timezone.utc).replace(tzinfo=None)

        if not end_time:
            if not parsed_events:
                return []
            end_time = parsed_events[-1][0] + timedelta(microseconds=1)
        elif end_time.tzinfo is not None:
            end_time = end_time.astimezone(timezone.utc).replace(tzinfo=None)

        # Build window intervals
        if include_empty:
            intervals = self.slice_time_range(start_time, end_time)
        else:
            step = timedelta(minutes=self.window_size_minutes)
            origin = datetime(1970, 1, 1)
            starts = sorted({dt - (dt - origin) % step for dt, _ in parsed_events if start_time <= dt < end_time})
            intervals = [(start, start + step) for start in starts]
        results = []

        cursor = 0
        for w_start, w_end in intervals:
            # Filter events in [w_start, w_end)
            w_events = []
            while cursor < len(parsed_events) and parsed_events[cursor][0] < w_end:
                dt, ev = parsed_events[cursor]
                if start_time <= dt < end_time:
                    w_events.append(ev)
                cursor += 1
            
            features, event_ids = self.extractor.extract_features(w_events, w_start, w_end)

            results.append({
                "device_id": device_id,
                "employee_id": employee_id,
                "window_start": w_start,
                "window_end": w_end,
                "window_size_minutes": self.window_size_minutes,
                "event_count": len(w_events),
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
                "features_json": features,
                "event_ids": event_ids
            })

        return results
