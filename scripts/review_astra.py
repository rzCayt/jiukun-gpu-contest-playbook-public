"""Preview or send one approved Astra review. Conversation state stays local."""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gpt-6.2-astra"
SHARED_CONTEXT = ROOT / "docs" / "ASTRA-共享上下文.md"
REVIEW_PROMPT = ROOT / "prompts" / "02-Astra-独立架构评审.md"
PROBLEMS = tuple("ABCDE")
HISTORY_TURNS = 2
TOKEN_BUDGETS = {"medium": 6500, "high": 12000, "xhigh": 24000}
CREDENTIAL = re.compile(
    r"(?:sk-(?:proj-|ant-|svcacct-)?[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{24,}|"
    r"github_pat_[A-Za-z0-9_]{25,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
OPENING_CONTEXT = (
    "PLAYBOOK.md",
    "docs/FAQ-正式赛速查.md",
    "docs/01-赛制与开赛卡.md",
    "docs/02-独立架构评审.md",
    "skills/contest-score-collaboration/SKILL.md",
    "skills/astra-independent-review/SKILL.md",
    "prompts/01-开赛与快速提问.md",
    "prompts/03-Astra-续审与二意见.md",
    "prompts/04-队友交接与送评.md",
    "prompts/05-评测协调开场.md",
    "prompts/06-题目负责人派单.md",
    "originals/pro/竞赛通用提示词(1).md",
)
REVIEW_FIELDS = ("priority", "primary", "alternative", "correctness", "experiment", "discard_if")
SESSION_FORMAT = {
    "type": "json_schema",
    "name": "astra_contest_review",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "reviews": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "problem": {"type": "string", "enum": list(PROBLEMS)},
                        **{field: {"type": "string"} for field in REVIEW_FIELDS},
                    },
                    "required": ["problem", *REVIEW_FIELDS],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["summary", "reviews"],
        "additionalProperties": False,
    },
}

def require_text(content, name):
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"Missing review text: {name}")
    if CREDENTIAL.search(content):
        raise ValueError(f"Credential-shaped value detected in review text: {name}")
    return content.strip()

def read_text(path):
    return require_text(path.read_text(encoding="utf-8-sig"), path.name)

def packet_for(brief, contexts, history, effort):
    review_instructions = read_text(REVIEW_PROMPT)
    shared = [read_text(SHARED_CONTEXT), *contexts]
    background = "\n\n".join(require_text(x, "shared context") for x in shared)
    history_messages = []
    for turn in history:
        history_messages.extend((
            {"role": "user", "content": require_text(turn["brief"], "previous brief")},
            {"role": "assistant", "content": require_text(turn["answer"], "previous answer")},
        ))
    messages = [*history_messages, {"role": "user", "content": require_text(brief, "current brief")}]
    return {
        "model": MODEL, "store": False, "stream": True,
        "reasoning": {"effort": effort}, "max_output_tokens": TOKEN_BUDGETS[effort],
        "text": {"verbosity": "low"},
        "instructions": review_instructions + "\n\n<shared-background>\n" + background + "\n</shared-background>",
        "input": messages,
    }

def completed_records(directory):
    paths = sorted(directory.glob("*.response.json"), key=lambda path: path.name, reverse=True)
    for path in paths:
        response = json.loads(path.read_bytes())
        if response["status"] != "completed" or not response["model"].startswith(MODEL):
            raise ValueError(f"Unexpected previous review state: {path.name}")
        yield response

def recent_history(directory, problem=None):
    records = []
    for response in completed_records(directory):
        if problem is not None and response["problem"] != problem:
            continue
        records.append({"brief": response["brief"], "answer": response["answer"]})
        if len(records) == HISTORY_TURNS or not response.get("followup", False):
            break
    if not records:
        raise FileNotFoundError("This problem has no completed review to continue.")
    return records[::-1]

def session_packet(directory, problem, brief, contexts, followup, effort):
    opening = next((record for record in completed_records(directory) if record["problem"] == "ALL"), None)
    if problem == "ALL":
        if opening is not None:
            raise ValueError("This round already has an opening review. Continue with problem A–E.")
        if tuple(re.findall(r"^## ([A-E])(?:[ \t]+[^\n]*)?$", brief, re.MULTILINE)) != PROBLEMS:
            raise ValueError("The opening brief must contain exactly one heading each for A–E in order.")
        shared = [read_text(ROOT / path) for path in OPENING_CONTEXT]
        history = []
        task = (
            "这是本场五题开场。逐题给 A–E 各一条 reviews 记录。priority 写优先级和依据，primary 和 "
            "alternative 给不同机制，correctness 写精度约束和最强反例，experiment 写一张判别实验，"
            "discard_if 写放弃首选的条件。summary 只记录获准复用的赛制、数学合同和已知观测，"
            "把各题的架构偏好、排序和推断写进 reviews。后续首次深审会只带 summary。"
        )
    else:
        if opening is None:
            raise FileNotFoundError("Complete the ALL opening review before starting a problem review.")
        shared = ["本场开场摘要\n" + opening["decisions"]["summary"]]
        history = recent_history(directory, problem) if followup else []
        task = (
            f"只评审 {problem} 题，reviews 只给该题一条。"
            "priority 写可兑现的增分与时间，primary 和 alternative 给不同机制，correctness 写"
            "精度约束和最强反例，experiment 写一张判别实验，discard_if 写放弃首选的条件。"
            "summary 简述本轮确认的事实。"
        )
    packet = packet_for(brief, [*shared, *contexts], history, effort)
    packet["instructions"] += "\n\n" + task
    packet["text"]["format"] = SESSION_FORMAT
    return packet, len(history)

def session_decisions(answer, problem):
    data = json.loads(answer)
    require_text(data["summary"], "session summary")
    expected = PROBLEMS if problem == "ALL" else (problem,)
    if sorted(review["problem"] for review in data["reviews"]) != list(expected):
        raise ValueError("Astra response did not cover exactly the requested problems.")
    for review in data["reviews"]:
        for field in REVIEW_FIELDS:
            require_text(review[field], field)
    return data

def terminal_response(stream):
    for line in stream:
        if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
            continue
        event = json.loads(line[6:])
        if event["type"] in {"response.completed", "response.incomplete", "response.failed"}:
            return event["response"]
        if event["type"] == "error":
            raise RuntimeError("OpenAI Responses API returned a streaming error.")
    raise RuntimeError("OpenAI Responses API closed the connection before a terminal event.")

def send(body):
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key or any(not 33 <= ord(c) <= 126 for c in key):
        raise ValueError("Set OPENAI_API_KEY in the local credential environment.")
    connection = http.client.HTTPSConnection("api.openai.com", timeout=180)
    try:
        connection.request("POST", "/v1/responses", body=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
        })
        result = connection.getresponse()
        if result.status != 200:
            raise RuntimeError(f"OpenAI Responses API HTTP {result.status}")
        return terminal_response(result)
    finally:
        connection.close()

def validate_answer(message, effort):
    if not message["model"].startswith(MODEL):
        raise ValueError("The returned model did not identify GPT-6.2 Astra.")
    if message["status"] != "completed":
        reason = (message.get("incomplete_details") or {}).get("reason", "unknown")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", reason):
            reason = "unknown"
        raise RuntimeError(f"Astra review status={message['status']}, reason={reason}")
    if message["reasoning"]["effort"] != effort:
        raise ValueError("Astra reported a different reasoning effort.")
    text = "\n".join(block["text"] for item in message["output"] if item["type"] == "message"
                     for block in item["content"] if block["type"] == "output_text")
    return require_text(text, "Astra answer")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", required=True, help="Competition slug")
    parser.add_argument("--problem", required=True, choices=(*PROBLEMS, "ALL"))
    parser.add_argument("--brief", required=True, type=Path)
    parser.add_argument("--context", action="append", type=Path, default=[])
    parser.add_argument("--session", action="store_true", help="Continue one local review session per round")
    parser.add_argument("--followup", action="store_true", help="Replay recent reviews for this problem")
    parser.add_argument("--send", action="store_true", help="Send the previewed material to the official API")
    parser.add_argument("--expected-sha256", help="Approved SHA-256 from a request preview")
    parser.add_argument("--effort", choices=tuple(TOKEN_BUDGETS), default="medium")
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".local-reviews")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.round):
        parser.error("--round must be a competition slug")
    if args.problem == "ALL" and (not args.session or args.followup):
        parser.error("--problem ALL requires --session and starts the round without --followup")
    if args.session and args.send and not args.expected_sha256:
        parser.error("Sending a session request requires --expected-sha256 from its preview")
    if args.expected_sha256 and (not args.send or not re.fullmatch(r"[0-9a-f]{64}", args.expected_sha256)):
        parser.error("--expected-sha256 requires --send and a lowercase SHA-256 digest")
    directory = args.state_dir.resolve() / args.round / ("session" if args.session else args.problem)
    brief = read_text(args.brief)
    contexts = [read_text(path) for path in args.context]
    if args.session:
        packet, prior_turns = session_packet(directory, args.problem, brief, contexts, args.followup, args.effort)
    else:
        history = recent_history(directory) if args.followup else []
        packet = packet_for(brief, contexts, history, args.effort)
        prior_turns = len(history)
    body = json.dumps(packet, ensure_ascii=False, indent=2).encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()
    if args.expected_sha256 and args.expected_sha256 != digest:
        parser.error("The request differs from its approved preview. Preview again before sending.")
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    base = directory / (timestamp + "-" + uuid.uuid4().hex[:8])
    with base.with_name(base.name + ".request.json").open("xb") as request_file:
        request_file.write(body)
    print(f"request={base.name}.request.json sha256={digest} prior_turns={prior_turns}", flush=True)
    if not args.send:
        return
    started = time.monotonic()
    message = send(body)
    latency_seconds = round(time.monotonic() - started, 3)
    answer = validate_answer(message, args.effort)
    record = {name: message[name] for name in ("id", "model", "status", "reasoning", "usage")}
    record.update(problem=args.problem, followup=args.followup, brief=brief, answer=answer,
                  request_sha256=digest, latency_seconds=latency_seconds)
    if args.session:
        record["decisions"] = session_decisions(answer, args.problem)
    pending = base.with_name(base.name + ".response.pending")
    with pending.open("x", encoding="utf-8") as receipt:
        json.dump(record, receipt, ensure_ascii=False, indent=2)
        receipt.write("\n")
    pending.rename(base.with_name(base.name + ".response.json"))
    print(f"completed model={record['model']} effort={args.effort} elapsed_s={latency_seconds}", flush=True)
    print(answer)

if __name__ == "__main__":
    main()
