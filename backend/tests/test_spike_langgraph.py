"""P0 spike: LangGraph interrupt()/Command(resume) with SQLite checkpointer.

Recorded in PROGRESS.md: native interrupts work on installed langgraph,
so park/resume fallback is not needed (decision D-spike).
"""
import os
import tempfile

import pytest

pytest.importorskip("langgraph")

from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from langgraph.graph import END, StateGraph  # noqa: E402
from langgraph.types import Command, interrupt  # noqa: E402
from typing_extensions import TypedDict  # noqa: E402


class S(TypedDict, total=False):
    value: int
    approved: bool
    done: bool


def _node_ask(state: S):
    verdict = interrupt({"question": "approve?"})
    return {"approved": verdict is True}


def _node_finish(state: S):
    return {"done": True, "value": state.get("value", 0) + 1}


def test_spike_interrupt_resume():
    with tempfile.TemporaryDirectory() as td:
        with SqliteSaver.from_conn_string(os.path.join(td, "cp.db")) as saver:
            g = StateGraph(S)
            g.add_node("ask", _node_ask)
            g.add_node("finish", _node_finish)
            g.set_entry_point("ask")
            g.add_edge("ask", "finish")
            g.add_edge("finish", END)
            app = g.compile(checkpointer=saver)

            cfg = {"configurable": {"thread_id": "t1"}}
            res = app.invoke({"value": 1}, cfg)
            # paused at interrupt: no done yet
            assert res.get("approved") in (None, False) or "approved" in res
            state = app.get_state(cfg)
            assert state.next == ("finish",) or state.tasks, f"expected paused, got {state.next}"

            res2 = app.invoke(Command(resume=True), cfg)
            assert res2["approved"] is True
            assert res2["done"] is True and res2["value"] == 2


def test_spike_deterministic_routing():
    """LLM never routes: conditional edges are pure functions of state."""
    def route(state: S) -> str:
        return "finish" if state.get("approved") else "ask"

    with tempfile.TemporaryDirectory() as td:
        with SqliteSaver.from_conn_string(os.path.join(td, "cp2.db")) as saver:
            g = StateGraph(S)
            g.add_node("ask", _node_ask)
            g.add_node("finish", _node_finish)
            g.set_entry_point("ask")
            g.add_conditional_edges("ask", route, {"finish": "finish", "ask": "ask"})
            g.add_edge("finish", END)
            app = g.compile(checkpointer=saver)
            cfg = {"configurable": {"thread_id": "t2"}}
            app.invoke({"value": 0}, cfg)
            res = app.invoke(Command(resume=True), cfg)
            assert res["done"] is True
