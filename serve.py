"""Entry point: serves the PLE WebSocket protocol on $PORT."""

import harness
import taskbridge
import telemetry


async def solve(session: taskbridge.Session) -> str:
    """Runs one task and prints its token and time counts to the serve log."""
    meter = telemetry.Telemetry()
    try:
        return await harness.solve(session, meter)
    finally:  # also after an error, or the evaluator's cancel
        meter.report()


if __name__ == "__main__":
    taskbridge.run(solve)
