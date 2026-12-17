"""The final check must run even when a dependency was skipped."""

import json
import os

REQUIRED = {
    "standards",
    "frontend",
    "api",
    "proxy",
    "portability",
    "recovery",
    "analysis",
}


def gate(needs):
    if set(needs) != REQUIRED:
        raise ValueError("Missing or unexpected dependency in gate")
    bad = {
        name: job.get("result")
        for name, job in needs.items()
        if job.get("result") != "success"
    }
    if bad:
        raise ValueError(f"Mandatory checks not successful: {bad}")


if __name__ == "__main__":
    gate(json.loads(os.environ["RESULTS"]))
    print("Every mandatory job passed.")
