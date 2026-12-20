# Contributing

Start with the [setup instructions](README.md#getting-started), [architecture](docs/architecture.md) and [roadmap](ROADMAP.md). Keep changes focused on the approved phase.

1. Check `git status --short --branch`. Preserve existing changes. Fetch the canonical remote and fast-forward local main. Use upstream for a fork.
2. Create a topic branch such as `docs/clarify-setup`. Describe the problem, trade-offs and expected behavior in English.
3. Add typed code and tests for success and failure cases. Keep documentation and the unreleased changelog current. For dependency changes update the relevant pinned requirements, then rebuild a fresh environment and run `python -m pip check`.
4. Run all [checks](README.md#testing), inspect `git diff --cached` and run `git diff --cached --check` before committing. Use a short commit subject such as `test: cover invalid command options`.
5. Open a pull request against main. Include scope, commands, actual results, limitations and any data or deployment impact. Resolve failed checks before merging.

Keep data and credentials out of patches, logs and screenshots. Follow the [security policy](SECURITY.md) for private reporting.
