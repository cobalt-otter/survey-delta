"""Measure SurveyDelta through the CLI using generated definitions."""

import argparse
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-m", "survey_delta"]
CHOICES = ("01", "1", "2", "3", "4", "5")
MEMORY_PROBE = """
import json
import runpy
import sys

try:
    import resource
except ImportError:
    import tracemalloc
    tracemalloc.start()

try:
    runpy.run_module("survey_delta", run_name="__main__")
finally:
    if "resource" in globals():
        divisor = 1024 ** 2 if sys.platform == "darwin" else 1024
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor
        kind = "peak_rss_mib"
    else:
        peak = tracemalloc.get_traced_memory()[1] / (1024 ** 2)
        kind = "peak_python_allocations_mib"
    print("benchmark-memory " + json.dumps({kind: round(peak, 2)}), file=sys.stderr)
"""


def write_schema(path, question_count, revision=False, with_options=True):
    questions = []
    options = []
    for index in range(question_count):
        question_id = f"Q{index + 1:05}"
        punctuation = "！" if revision and index % 200 == 0 else "？"
        questions.append(
            {
                "question_id": question_id,
                "type": "single_choice" if with_options else "text",
                "wording": f"Item {index + 1} / 请选择{punctuation}",
                "required": index % 4 == 0,
                "metadata": {"section": "Synthetic / 合成"},
            }
        )
        if with_options:
            codes = reversed(CHOICES) if revision and index == 0 else CHOICES
            options.extend(
                {"question_id": question_id, "code": code, "label": f"Option {code} / 选项 {code}"}
                for code in codes
            )
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(
            {"schema_version": 1, "questions": questions, "options": options},
            stream,
            ensure_ascii=False,
            separators=(",", ":"),
        )


def invoke(command, expected_exit, timeout):
    started = perf_counter()
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout
    )
    elapsed = perf_counter() - started
    if result.returncode != expected_exit:
        detail = (result.stderr.strip() or result.stdout.strip())[-600:]
        raise ValueError(f"expected exit {expected_exit}, got {result.returncode}. {detail}")
    return elapsed, result


def latency(samples):
    return {"median_seconds": round(median(samples), 4), "max_seconds": round(max(samples), 4)}


def compare_case(folder, name, question_count, runs, timeout):
    before = folder / f"{name}-before.json"
    after = folder / f"{name}-after.json"
    write_schema(before, question_count)
    write_schema(after, question_count, revision=True)
    out = folder / name
    args = ["compare", str(before), str(after), "--out", str(out)]
    timings = [invoke(CLI + args, 1, timeout)[0] for _ in range(runs)]
    _, probe = invoke([sys.executable, "-c", MEMORY_PROBE, *args], 1, timeout)
    marker = next(
        (line for line in probe.stderr.splitlines() if line.startswith("benchmark-memory ")), None
    )
    if marker is None:
        raise ValueError("could not measure peak memory")
    memory = json.loads(marker.partition(" ")[2])
    with (out / "report.json").open(encoding="utf-8") as stream:
        report = json.load(stream)
    if report.get("severity") != "review" or not (out / "report.html").is_file():
        raise ValueError("benchmark comparison did not produce the expected review report")
    return {
        "questions": question_count,
        "options_per_definition": question_count * len(CHOICES),
        "total_input_bytes": before.stat().st_size + after.stat().st_size,
        "changes": len(report["changes"]),
        "exit_code": 1,
        **latency(timings),
        **memory,
    }


def validate_limit(folder, timeout):
    oversized = folder / "over-question-limit.json"
    write_schema(oversized, 10_001, with_options=False)
    out = folder / "rejected"
    elapsed, result = invoke(
        CLI + ["compare", str(oversized), str(folder / "typical-before.json"), "--out", str(out)],
        3,
        timeout,
    )
    if "at most 10000 questions" not in result.stderr or (out / "report.json").exists():
        raise ValueError("expected a question-limit diagnostic and no comparison report")
    return {"questions": 10_001, "exit_code": 3, "seconds": round(elapsed, 4)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3, help="repeat each elapsed-time measurement")
    parser.add_argument("--large-questions", type=int, default=2_500)
    parser.add_argument("--timeout", type=int, default=30, help="per-child time limit in seconds")
    parser.add_argument("--json", action="store_true", help="print structured measurements")
    args = parser.parse_args()
    if not 1 <= args.runs <= 7 or not 40 <= args.large_questions <= 5_000 or not 1 <= args.timeout <= 90:
        parser.error("use 1–7 runs, 40–5000 large-case questions and a 1–90 second timeout")

    try:
        startup = [invoke(CLI + ["--version"], 0, args.timeout) for _ in range(args.runs)]
        build = ROOT / "build"
        build.mkdir(exist_ok=True)
        with TemporaryDirectory(prefix="benchmark-", dir=build) as temporary:
            folder = Path(temporary)
            result = {
                "environment": {
                    "system": platform.system(),
                    "version": platform.mac_ver()[0] or platform.release(),
                    "architecture": platform.machine(),
                    "python": platform.python_version(),
                    "cli": startup[0][1].stdout.strip(),
                },
                "runs": args.runs,
                "cold_process_startup": latency([elapsed for elapsed, _ in startup]),
                "typical": compare_case(folder, "typical", 40, args.runs, args.timeout),
                "large": compare_case(folder, "large", args.large_questions, args.runs, args.timeout),
                "limit_rejection": validate_limit(folder, args.timeout),
            }
    except subprocess.TimeoutExpired:
        parser.exit(1, f"A benchmark command exceeded the {args.timeout}s per-child limit.\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Benchmark stopped. {exc}\n")

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        environment = result["environment"]
        print(f"{environment['cli']} · Python {environment['python']} · "
              f"{environment['system']} {environment['version']} {environment['architecture']}")
        print(f"Median of {args.runs} fresh processes per case")
        print(f"CLI startup  {result['cold_process_startup']['median_seconds']:.3f}s")
        for name in ("typical", "large"):
            case = result[name]
            memory_key = next(key for key in case if key.startswith("peak_"))
            metric = "RSS" if memory_key == "peak_rss_mib" else "Python allocations"
            print(f"{name.title():<12} {case['median_seconds']:.3f}s median · "
                  f"{case['questions']} questions · {case['options_per_definition']} options · "
                  f"{case[memory_key]:.2f} MiB peak {metric}")
        limit = result["limit_rejection"]
        print(f"Limit check  {limit['seconds']:.3f}s · {limit['questions']} questions · exit 3")


if __name__ == "__main__":
    main()
