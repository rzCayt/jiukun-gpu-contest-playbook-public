"""Assemble a Run-only CUDA source and compare its paired event timings."""

import argparse
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
from statistics import median


EVENT = re.compile(r"\bH20_(DEVICE|ERROR|CHECK|PAIR_COMPLETE|PAIR|COMPLETE)\b(.*)")
CASE = r"[A-Za-z0-9_.-]+"


def compose(sources, fixture, output):
    paths = [*sources, Path(__file__).with_name("pair_cuda.cuh"), fixture]
    chunks = []
    hashes = []
    for path in paths:
        data = path.read_bytes()
        source = data.decode("utf-8")
        if "\ufeff" in source or "\0" in source or re.search(r'(?m)^\s*#\s*include\s+"', source):
            raise ValueError(f"{path}: use UTF-8 and flatten quoted local includes")
        hashes.append((path, sha256(data).hexdigest()))
        chunks.append(source.replace("\r\n", "\n").rstrip("\n"))
    result = ("\n\n".join(chunks) + "\n").encode("utf-8")
    with output.open("xb") as stream:
        stream.write(result)
    return [*hashes, (output, sha256(result).hexdigest())]


def summarize(log, cases, rounds, arms, scenarios):
    if rounds < 4 or rounds % 4 or arms < 2 or scenarios < 1:
        raise ValueError("Use a positive multiple of 4 rounds, at least 2 arms and 1 scenario")
    if not cases or len(set(cases)) != len(cases) or any(not re.fullmatch(CASE, case) for case in cases):
        raise ValueError("Supply unique case labels using letters, digits, dots, hyphens or underscores")

    events = []
    for line in log.splitlines():
        event = EVENT.search(line)
        if event:
            kind, payload = event.groups()
            if kind == "ERROR":
                raise ValueError(f"CUDA diagnostic failed: {line}")
            events.append((kind, payload.strip()))
    events = iter(events)

    def take(kind, pattern):
        event = next(events, None)
        match = re.fullmatch(pattern, event[1]) if event and event[0] == kind else None
        if match is None:
            raise ValueError(f"Expected H20_{kind} {pattern}; found {event!r}")
        return match

    device = take("DEVICE", r"name=(.+) sm=(\d+)").group(0)
    reports = {}
    for case in cases:
        label = re.escape(case)
        for scenario in range(scenarios):
            for mode in range(1, arms):
                error = take("CHECK", rf"case={label} scenario={scenario} mode={mode} failure=0 max_abs=(\S+)")
                if not isfinite(float(error[1])) or float(error[1]) < 0:
                    raise ValueError(f"{case}: invalid max_abs {error[1]}")
        samples = {mode: [] for mode in range(arms)}
        for rep in range(rounds):
            order = range(arms) if rep % 4 in (0, 3) else reversed(range(arms))
            for mode in order:
                timing = take("PAIR", rf"case={label} rep={rep} mode={mode} ms=(\S+)")
                us = float(timing[1]) * 1000
                if not isfinite(us) or us <= 0:
                    raise ValueError(f"{case}: invalid timing {timing[1]} ms")
                samples[mode].append(us)
        take("PAIR_COMPLETE", rf"case={label}")
        reports[case] = samples

    take("COMPLETE", "")
    if next(events, None) is not None:
        raise ValueError("Expected exactly one diagnostic after collecting Run output")
    return device, reports


def print_summary(device, reports):
    print(device)
    print("case\tarm\tmedian_us\tpaired_saved_us\tmin_saved_us\tmax_saved_us\twins")
    for case, samples in reports.items():
        baseline = samples[0]
        for mode, values in samples.items():
            saved = [left - right for left, right in zip(baseline, values)]
            wins = sum(value > 0 for value in saved)
            print(
                f"{case}\t{mode}\t{median(values):.3f}\t{median(saved):+.3f}\t"
                f"{min(saved):+.3f}\t{max(saved):+.3f}\t{wins}/{len(saved)}"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("compose")
    build.add_argument("sources", type=Path, nargs="*")
    build.add_argument("--fixture", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    analyze = commands.add_parser("summarize")
    analyze.add_argument("log", type=Path)
    analyze.add_argument("--case", action="append", required=True, help="Repeat in diagnostic order")
    analyze.add_argument("--rounds", type=int, default=8)
    analyze.add_argument("--arms", type=int, default=2)
    analyze.add_argument("--scenarios", type=int, default=2)
    args = parser.parse_args()
    if args.command == "compose":
        for path, digest in compose(args.sources, args.fixture, args.output):
            print(f"{digest}  {path}")
    else:
        print_summary(*summarize(
            args.log.read_text(encoding="utf-8"), args.case, args.rounds, args.arms, args.scenarios
        ))


if __name__ == "__main__":
    main()
