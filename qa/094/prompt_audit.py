"""Capture synthetic request composition and tokenize it with the upstream Qwen tokenizer."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tokenizers import Tokenizer


GROUPS = {
    "personality": ("personality",),
    "identity": ("identity", "active_operator_profile", "saved_operator_identity"),
    "retrieval": ("relevant_memories", "shared_memories", "knowledge", "skills", "active_goals", "recent_feedback"),
    "history": ("recent_session_turns", "recalled_session_turns"),
    "environment": ("self_model",),
}


def token_components(messages, question, tokenizer):
    chunks = []
    ranges = []
    length = 0

    def append(content, category):
        nonlocal length
        if content:
            chunks.append(content)
            ranges.append((length, length + len(content), category))
            length += len(content)

    for index, message in enumerate(messages):
        role, content = message["role"], message["content"]
        append("<|im_start|>" + role + "\n", "formatting_or_other_reference")
        if role == "system":
            append(content, "system_instructions")
            append("\n\n", "formatting_or_other_reference")
        elif index == len(messages) - 1:
            marker = "Local reference data (JSON):\n"
            final_heading = "\n\nCurrent request:\n"
            request_after_reference = content.startswith(marker) and content.endswith(final_heading + question)
            if request_after_reference:
                content = content.removesuffix(final_heading + question)
            if content.startswith(question):
                append(question, "user_input")
                content = content[len(question):]
            if content.lstrip().startswith(marker):
                data = json.loads(content.lstrip().removeprefix(marker))["context"]
                details = []
                for group, keys in GROUPS.items():
                    for key in keys:
                        if key not in data:
                            continue
                        field = json.dumps(key) + ":" + json.dumps(data[key], separators=(",", ":"), ensure_ascii=False)
                        start = content.find(field)
                        if start >= 0:
                            details.append((start, start + len(field), group))
                cursor = 0
                for start, end, group in sorted(details):
                    append(content[cursor:start], "formatting_or_other_reference")
                    append(content[start:end], group)
                    cursor = end
                append(content[cursor:], "formatting_or_other_reference")
            else:
                append(content, "formatting_or_other_reference")
            if request_after_reference:
                append(final_heading, "formatting_or_other_reference")
                append(question, "user_input")
        else:
            append(content, "history")
        append("<|im_end|>\n", "formatting_or_other_reference")
    append("<|im_start|>assistant\n", "formatting_or_other_reference")
    encoded = tokenizer.encode("".join(chunks), add_special_tokens=False)
    components = Counter()
    cursor = 0
    for start, end in encoded.offsets:
        while cursor + 1 < len(ranges) and start >= ranges[cursor][1]:
            cursor += 1
        group = ranges[cursor][2] if start < end else "formatting_or_other_reference"
        components[group] += 1
    return dict(components), len(encoded.ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("tokenizer", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ordinary", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_mind import DEFAULT_MODEL, LocalModel

    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    glossary = {"compact": {}, "lean": {"lean_prompt": True}, "scoped": {"scoped_prompt": True},
                "prefix": {"scoped_prompt": True, "reusable_prefix": True},
                "standalone": {"standalone_prompt": True}}
    if args.ordinary:
        glossary["ordinary"] = {"ordinary_prompt": True}
    rows = []
    with TemporaryDirectory() as directory:
        for profile, properties in glossary.items():
            model = LocalModel(DEFAULT_MODEL, cpu_threads=2, gpu_layers=0, **properties)
            response = b'{"message":{"content":"Synthetic answer for request construction."},"done_reason":"stop"}'
            with closing(DesktopSession(Path(directory) / (profile + ".sqlite3"), model=model, speech=object())) as session:
                with patch.object(model, "_read_chat", return_value=response) as transport:
                    for question in ("Hi MIA, good morning! How's it going?", "Hello, can you hear me?",
                                     "Why does warm air rise above a radiator?"):
                        if question.startswith("Why"):
                            session.mind.clear_context()
                        session.respond(question, lambda _: None)
                        request = transport.call_args.args[0]
                        messages = json.loads(request.data)["messages"]
                        components, total = token_components(messages, question, tokenizer)
                        rows.append({"mode": profile, "prompt": question, "scope": model.last_metrics["context_scope"],
                                     "wire_bytes": len(request.data), "estimated_qwen_chatml_tokens": total,
                                     "token_components": components})
    with args.tokenizer.open("rb") as file:
        checksum = file_digest(file, "sha256").hexdigest()
    args.output.write_text(json.dumps({
        "method": "Tokenizer-based composition estimate, synthetic request capture, no inference",
        "tokenizer_sha256": checksum, "rows": rows,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
