"""Command line for the PROJECT SENTIENCE demonstration.

prepare registers participants and proposes a plan.
approve records a named person's approval.
execute calls the existing runtime.
review records that person's approved, rejected, or inconclusive decision.

The backend process does not run these commands on startup.
"""

import argparse
import sys
from datetime import datetime

from app.demonstration.service import (
    DemonstrationError,
    approve_demonstration,
    clock,
    execute_demonstration,
    prepare_demonstration,
    review_demonstration,
)
from app.infrastructure.database import SessionLocal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.demo",
        description="Prepare and review the PROJECT SENTIENCE demonstration. Nothing here approves itself.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare = commands.add_parser("prepare", help="Register agents and propose the plan")
    _person_args(prepare)

    approve = commands.add_parser("approve", help="Approve the proposed plan as a named person")
    _person_args(approve)

    commands.add_parser("execute", help="Execute the approved plan with the research runtime")

    review = commands.add_parser("review", help="Record a human review decision")
    _person_args(review)
    review.add_argument(
        "--decision",
        required=True,
        choices=("approved", "rejected", "inconclusive"),
    )

    args = parser.parse_args(argv)
    try:
        occurred_at = _occurred_at(args)
    except DemonstrationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    session = SessionLocal()
    try:
        if args.command == "prepare":
            run = prepare_demonstration(session, actor_id=args.actor_id, occurred_at=occurred_at)
        elif args.command == "approve":
            run = approve_demonstration(session, actor_id=args.actor_id, occurred_at=occurred_at)
        elif args.command == "execute":
            run = execute_demonstration(session)
        else:
            run = review_demonstration(
                session,
                actor_id=args.actor_id,
                decision=args.decision,
                occurred_at=occurred_at,
            )
    except DemonstrationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        session.close()
    print(f"scenario_status={run.status.value}")
    print(f"run_id={run.id}")
    print(f"correlation_id={run.correlation_id}")
    return 0


def _person_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--actor-id", required=True, help="Identifier of the person performing this action")
    parser.add_argument(
        "--occurred-at",
        default=None,
        help="Timezone-aware time for the ledger. Defaults to the current UTC time.",
    )


def _occurred_at(args: argparse.Namespace) -> datetime:
    raw = getattr(args, "occurred_at", None)
    if raw is None:
        return clock()
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise DemonstrationError("occurred_at must be a timezone-aware time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise DemonstrationError("occurred_at must be a timezone-aware time")
    return parsed


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except DemonstrationError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
