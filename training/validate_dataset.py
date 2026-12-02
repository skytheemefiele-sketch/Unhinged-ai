"""Validate the SHADOW supervised fine-tuning JSONL dataset."""
import json
import sys
from pathlib import Path


def validate(path: Path) -> int:
    count = 0
    errors = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_number}: invalid JSON: {exc}")
            continue

        messages = record.get("messages") if isinstance(record, dict) else None
        if not isinstance(messages, list) or len(messages) < 2:
            errors.append(f"line {line_number}: messages must contain at least two entries")
            continue
        if not all(
            isinstance(message, dict)
            and message.get("role") in {"system", "user", "assistant"}
            and isinstance(message.get("content"), str)
            and message["content"].strip()
            for message in messages
        ):
            errors.append(f"line {line_number}: invalid message role or empty content")
            continue
        if messages[0]["role"] != "user":
            errors.append(f"line {line_number}: first message must be user")
        if messages[-1]["role"] != "assistant":
            errors.append(f"line {line_number}: final message must be assistant")
        count += 1

    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        raise SystemExit(1)
    print(f"Valid dataset: {count} records")
    return count


if __name__ == "__main__":
    dataset = Path(__file__).with_name("coding_repairs.jsonl")
    validate(dataset)
