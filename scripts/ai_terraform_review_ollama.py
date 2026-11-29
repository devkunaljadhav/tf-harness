import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(os.environ.get("PROJECT_ROOT", Path.cwd())).resolve()
PLAN_JSON = PROJECT_ROOT / os.environ.get("PLAN_JSON", "plan.json")
CHECKOV_JSON = PROJECT_ROOT / os.environ.get("CHECKOV_JSON", "checkov-report.json")
OUTPUT_FILE = PROJECT_ROOT / os.environ.get("AI_REVIEW_OUTPUT", "reports/ai-review.md")


def read_json_file(path: Path) -> Any:
    if path.is_dir():
        raise ValueError(f"{path} is a directory; expected a JSON file")

    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path}: {error}") from error


def summarize_plan(plan):
    changes = plan.get("resource_changes", [])

    summary = {
        "create": [],
        "update": [],
        "delete": [],
        "replace": [],
        "no_op": []
    }

    for item in changes:
        address = item.get("address", "unknown")
        actions = item.get("change", {}).get("actions", [])

        if actions == ["create"]:
            summary["create"].append(address)
        elif actions == ["update"]:
            summary["update"].append(address)
        elif actions == ["delete"]:
            summary["delete"].append(address)
        elif "delete" in actions and "create" in actions:
            summary["replace"].append(address)
        else:
            summary["no_op"].append(address)

    return summary


def summarize_checkov(checkov: Any) -> dict[str, Any]:
    if isinstance(checkov, list):
        results = checkov[0].get("results", {}) if checkov else {}
    elif isinstance(checkov, dict):
        results = checkov.get("results", checkov)
    else:
        results = {}
    failed_checks = results.get("failed_checks", [])
    passed_checks = results.get("passed_checks", [])

    failed_summary = []

    for item in failed_checks:
        failed_summary.append({
            "check_id": item.get("check_id"),
            "check_name": item.get("check_name"),
            "resource": item.get("resource"),
            "file_path": item.get("file_path")
        })

    return {
        "passed_count": len(passed_checks),
        "failed_count": len(failed_checks),
        "failed_checks": failed_summary
    }


def build_prompt(plan_summary, checkov_summary):
    return f"""
You are a senior DevSecOps engineer reviewing a Terraform deployment.

Review the Terraform plan summary and Checkov security scan.

Terraform plan summary:
{json.dumps(plan_summary, indent=2)}

Checkov summary:
{json.dumps(checkov_summary, indent=2)}

Give the result in this exact markdown format:

# AI Terraform Review

## Summary

## Terraform Change Analysis

## Checkov Findings

## Risk Score

Use a score from 1 to 10.

## Final Decision

Use only one of these:
APPROVE
APPROVE_WITH_CAUTION
REJECT

## Recommended Fixes

Keep the explanation simple for a beginner DevOps engineer.
"""


def call_ollama(prompt: str) -> str:
    ollama_url = os.environ.get("OLLAMA_URL")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")

    if not ollama_url:
        raise RuntimeError(
            "OLLAMA_URL is missing. "
            "Example: http://172.17.0.1:11434/api/generate"
        )

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        ollama_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        timeout = int(os.environ.get("OLLAMA_TIMEOUT_SECONDS", "300"))
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result.get("response", "")
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"Ollama returned HTTP {error.code}: {error.reason}"
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to Ollama at {ollama_url}: {error.reason}"
        ) from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Ollama returned invalid JSON: {error}") from error


def main():
    try:
        plan = read_json_file(PLAN_JSON)
        checkov = read_json_file(CHECKOV_JSON)

        plan_summary = summarize_plan(plan)
        checkov_summary = summarize_checkov(checkov)
        prompt = build_prompt(plan_summary, checkov_summary)
        review = call_ollama(prompt)

        if not review.strip():
            raise RuntimeError("Ollama returned an empty review")

        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT_FILE.write_text(review.strip() + "\n", encoding="utf-8")

        print(review)
        print(f"\nAI review saved to: {OUTPUT_FILE}")

        enforce = os.environ.get("ENFORCE_AI_DECISION", "false").lower()
        if enforce == "true" and "REJECT" in review.upper():
            print("AI decision is REJECT. Failing pipeline.")
            return 2
        return 0
    except (FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
