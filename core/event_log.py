"""
core/event_log.py — AI Bravo Append-Only Event Log

Inspired by OpenAlice's event-log architecture:
  - Dual-write: every event goes to disk (JSONL) AND in-memory ring buffer
  - In-memory buffer for fast real-time queries (last N events)
  - Disk is source of truth for crash recovery
  - Type-safe events with subscriber pattern
  - Causal chain: events can reference parent events (causedBy)

Event Types:
  trade.signal    — signal generated
  trade.approved  — passed all gates
  trade.rejected  — rejected by gate/guard
  trade.executed  — order filled
  trade.closed    — position closed
  risk.warning    — risk threshold approached
  risk.halt       — trading halted
  heartbeat.ok    — heartbeat check, nothing to report
  heartbeat.alert — heartbeat triggered notification
  system.start    — engine started
  system.stop     — engine stopped
  news.high       — high-impact news detected
  qis.report      — QIS analysis completed
"""

import json
import logging
import os
import time
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

log = logging.getLogger("BravoEventLog")

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
LOG_FILE = os.path.join(LOG_DIR, "events.jsonl")


class EventLogEntry:
    """Single event in the log."""
    __slots__ = ("seq", "ts", "type", "payload", "caused_by")

    def __init__(self, seq: int, ts: float, event_type: str,
                 payload: Dict, caused_by: Optional[int] = None):
        self.seq = seq
        self.ts = ts
        self.type = event_type
        self.payload = payload
        self.caused_by = caused_by

    def to_dict(self) -> Dict:
        d = {
            "seq": self.seq,
            "ts": self.ts,
            "type": self.type,
            "payload": self.payload,
        }
        if self.caused_by is not None:
            d["causedBy"] = self.caused_by
        return d

    @classmethod
    def from_dict(cls, d: Dict) -> "EventLogEntry":
        return cls(
            seq=d["seq"],
            ts=d["ts"],
            event_type=d["type"],
            payload=d.get("payload", {}),
            caused_by=d.get("causedBy"),
        )


EventListener = Callable[[EventLogEntry], None]


class EventLog:
    """
    Append-only event log with in-memory ring buffer.
    Thread-safe writes, lock-free reads from buffer.
    """

    DEFAULT_BUFFER_SIZE = 500

    def __init__(self, log_path: str = LOG_FILE, buffer_size: int = DEFAULT_BUFFER_SIZE):
        self._log_path = log_path
        self._buffer_size = buffer_size
        self._buffer: deque = deque(maxlen=buffer_size)
        self._seq: int = 0
        self._lock = threading.Lock()
        self._listeners: List[EventListener] = []
        self._type_listeners: Dict[str, List[EventListener]] = {}

        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        self._recover_state()
        log.info("EventLog initialized: %s (seq=%d, buffered=%d)",
                 log_path, self._seq, len(self._buffer))

    def _recover_state(self):
        """Load tail of existing log into buffer, restore seq counter."""
        if not os.path.exists(self._log_path):
            return

        entries = []
        try:
            with open(self._log_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entries.append(EventLogEntry.from_dict(json.loads(line)))
                    except (json.JSONDecodeError, KeyError):
                        continue
        except Exception as exc:
            log.warning("EventLog recovery error: %s", exc)
            return

        if entries:
            self._seq = entries[-1].seq
            tail = entries[-self._buffer_size:]
            self._buffer.extend(tail)

    # ──────────────────────────────────────────────────────────────────
    # APPEND
    # ──────────────────────────────────────────────────────────────────

    def append(self, event_type: str, payload: Dict,
               caused_by: Optional[int] = None) -> EventLogEntry:
        """
        Append a new event. Writes to disk first, then memory.
        Returns the created entry.
        """
        with self._lock:
            self._seq += 1
            entry = EventLogEntry(
                seq=self._seq,
                ts=time.time(),
                event_type=event_type,
                payload=payload,
                caused_by=caused_by,
            )

            # Disk write (append)
            try:
                with open(self._log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry.to_dict()) + "\n")
            except Exception as exc:
                log.error("EventLog write error: %s", exc)

            # Memory write
            self._buffer.append(entry)

        # Fan-out to subscribers (outside lock)
        for fn in self._listeners:
            try:
                fn(entry)
            except Exception:
                pass
        type_fns = self._type_listeners.get(event_type, [])
        for fn in type_fns:
            try:
                fn(entry)
            except Exception:
                pass

        return entry

    # ──────────────────────────────────────────────────────────────────
    # QUERY
    # ──────────────────────────────────────────────────────────────────

    def recent(self, limit: int = 50, event_type: str = None,
               after_seq: int = 0) -> List[Dict]:
        """Query the in-memory buffer (fast, no disk I/O)."""
        results = []
        for entry in self._buffer:
            if entry.seq <= after_seq:
                continue
            if event_type and entry.type != event_type:
                continue
            results.append(entry.to_dict())
            if len(results) >= limit:
                break
        return results

    def read_disk(self, limit: int = 200, event_type: str = None,
                  after_seq: int = 0) -> List[Dict]:
        """Read events from disk (slower, full history)."""
        if not os.path.exists(self._log_path):
            return []

        results = []
        try:
            with open(self._log_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                        if d.get("seq", 0) <= after_seq:
                            continue
                        if event_type and d.get("type") != event_type:
                            continue
                        results.append(d)
                        if len(results) >= limit:
                            break
                    except (json.JSONDecodeError, KeyError):
                        continue
        except Exception as exc:
            log.warning("EventLog read error: %s", exc)

        return results

    def last_seq(self) -> int:
        return self._seq

    # ──────────────────────────────────────────────────────────────────
    # SUBSCRIBE
    # ──────────────────────────────────────────────────────────────────

    def subscribe(self, listener: EventListener):
        """Subscribe to ALL events."""
        self._listeners.append(listener)

    def subscribe_type(self, event_type: str, listener: EventListener):
        """Subscribe to events of a specific type."""
        self._type_listeners.setdefault(event_type, []).append(listener)

    # ──────────────────────────────────────────────────────────────────
    # CONVENIENCE EMITTERS
    # ──────────────────────────────────────────────────────────────────

    def log_signal(self, asset: str, action: str, confidence: float,
                   source: str, **extra) -> EventLogEntry:
        return self.append("trade.signal", {
            "asset": asset, "action": action,
            "confidence": confidence, "source": source, **extra,
        })

    def log_rejected(self, asset: str, action: str, reason: str,
                     gate: str, caused_by: int = None) -> EventLogEntry:
        return self.append("trade.rejected", {
            "asset": asset, "action": action,
            "reason": reason, "gate": gate,
        }, caused_by=caused_by)

    def log_executed(self, asset: str, action: str, amount: float,
                     price: float, ticket: str = "",
                     caused_by: int = None, **extra) -> EventLogEntry:
        return self.append("trade.executed", {
            "asset": asset, "action": action,
            "amount": amount, "price": price,
            "ticket": ticket, **extra,
        }, caused_by=caused_by)

    def log_risk(self, level: str, reason: str, **extra) -> EventLogEntry:
        etype = "risk.halt" if level == "HALT" else "risk.warning"
        return self.append(etype, {"level": level, "reason": reason, **extra})

    def log_heartbeat(self, status: str, reason: str = "",
                      content: str = "") -> EventLogEntry:
        etype = "heartbeat.alert" if status == "CHAT_YES" else "heartbeat.ok"
        return self.append(etype, {
            "status": status, "reason": reason, "content": content,
        })

    def log_system(self, action: str, **extra) -> EventLogEntry:
        return self.append(f"system.{action}", extra)

    def close(self):
        self._listeners.clear()
        self._type_listeners.clear()
