# Performance

Run the benchmark from the SurveyDelta checkout with its runtime dependencies installed.

```console
python scripts/benchmark.py --runs 3 --json
```

The benchmark starts a fresh Python process for each timed sample. The startup case runs `survey-delta --version` through the equivalent `python -m survey_delta` entry. Both comparison cases read two synthetic JSON definitions, exercise bilingual strings and exact `01` and `1` codes, and write comparison reports under the checkout's ignored `build/` directory. Each new version changes punctuation and reorders choices. Generating the test files happens before timing. The operating system may retain filesystem pages between runs.

## Mac measurements

macOS 27.2.1 on arm64, CPython 3.9.6, SurveyDelta 1.0.0. Each timing is the median and maximum of three runs. Peak memory comes from a separate invocation of the same CLI.

| Case | Questions per input | Options per input | Combined JSON bytes | Median time | Max time | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold process startup | 0 | 0 | 0 | 0.028 s | 0.031 s | — |
| Typical comparison | 40 | 240 | 43,494 | 0.084 s | 0.084 s | 23.69 MiB |
| Large comparison | 2,500 | 15,000 | 2,721,628 | 0.346 s | 0.358 s | 48.92 MiB |

Both comparisons returned exit 1 and produced a review report. The benchmark also verified that a 10,001-question definition returned exit 3 in 0.115 s, named the question limit, and produced no report. A separate 38,694-byte CSV ZIP containing 4,500 synthetic questions crossed the 16 MiB logical text limit. Validation returned exit 3 at `questions.csv!C4292` in 0.146 s.

macOS and Linux use each child process's peak resident set size. On Windows the benchmark reports peak Python allocations from a separate traced process. The Windows metric excludes native allocations and is reported under its own key. These measurements cover the CLI. Browser comparison runs in a worker and the Cancel action terminates it.

## Work limits

Imports limit each input to 8 MiB, each archive to 32 MiB uncompressed and each definition to 10,000 questions, 50,000 options and 16 MiB of logical UTF-8 text across string fields. The benchmark itself limits its large case to 5,000 questions and applies a 30-second timeout per child by default. A slower machine can adjust the sample size or timeout with `--large-questions` and `--timeout`. Pass `--runs 1` for a short verification run.
