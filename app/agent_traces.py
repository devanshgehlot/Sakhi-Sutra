"""Persistence helper for one Recovery Agent attempt at a time."""

import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.engines.recovery_agent import run_with_one_retry
from app.models import AgentTrace


def save_recovery_attempt(db: Session, *, inputs: dict, tool_calls: list,
                          output, validator_result: dict) -> AgentTrace:
    """Add one Lyzr attempt trace; caller controls commit/rollback."""
    row = AgentTrace(
        id=str(uuid4()),
        agent="recovery_agent",
        inputs=inputs,
        tool_calls=tool_calls,
        output=output if isinstance(output, dict) else {"raw": output},
        validator_result=json.dumps(validator_result, sort_keys=True),
    )
    db.add(row)
    return row


def run_and_trace_recovery_agent(db: Session, *, inputs: dict, tool_calls: list,
                                 tool_results, invoke):
    """Run with one validator retry and persist a trace row for each attempt."""
    result = run_with_one_retry(invoke, tool_results)
    trace_ids = []
    for index, attempt in enumerate(result["attempts"], start=1):
        row = save_recovery_attempt(db,
            inputs={**inputs, "attempt": index},
            tool_calls=tool_calls,
            output=attempt["output"],
            validator_result=attempt["validator_result"],
        )
        trace_ids.append(row.id)
    db.commit()
    result["trace_ids"] = trace_ids
    return result
