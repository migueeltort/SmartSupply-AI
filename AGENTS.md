# Mandatory working rules

These instructions apply to every future session and every directory in this repository.

## Start each task from current main

1. Read this file, the README, the roadmap and relevant design notes. Identify the authorized phase and acceptance criteria. Do not start a later phase without the owner's explicit authorization.
2. Always inspect `git status --short --branch` and `git remote -v` before editing. Preserve existing work. Never discard, stash, reformat or commit unrelated changes. If a safe switch is impossible, use a separate clean worktree or ask the owner.
3. Before every task, update main from the verified canonical remote. For a clean checkout with origin as the canonical remote, run the following commands.

   ```sh
   git fetch origin
   git switch main
   git merge --ff-only origin/main
   git status --short --branch
   git switch -c type/short-description
   ```

   Replace the branch example with a specific name. If the remote is missing, unreachable or divergent, report the issue and resolve synchronization before starting new development. Never claim an offline checkout is current. The initial publication of a new repository must verify owner and name availability before creating origin.
4. Work on one dedicated branch per task. Keep main for reviewed changes. Limit edits to the agreed scope and inspect status again before handoff.

## Implementation and evidence

- Use English for names, documentation, tests, comments and commits. Write small, modular Python functions with typed parameters and returns. Keep business logic under src/smartsupply and adapters thin.
- Prefer the simplest design that meets the acceptance criteria. Explain significant technical decisions, alternatives and trade-offs in the architecture notes. Justify and pin new dependencies.
- Keep documentation, examples, changelog and status aligned with actual behavior. Add tests for every new feature and regression tests for fixes. Include failure and boundary cases.
- Respect temporal cutoffs. Fit transformations on training folds only. Record inputs, versions, seeds, splits, parameters and evaluation conditions for experiments.
- Never fabricate test results, benchmarks, model quality, deployments or usage. Distinguish passed, failed, blocked and unexecuted checks. Do not mark a phase complete until every criterion has supporting evidence.

## Security and authorization

- Validate untrusted input, use parameterized SQL, apply least privilege and avoid sensitive logs. Keep checks on untrusted contributions free of secrets.
- Never introduce credentials, tokens, private keys, passwords, private datasets or sensitive personal data into version control, examples, notebooks, artifacts or public messages. Review data licenses and inspect actual diffs even when ignore rules exist.
- Obtain explicit approval before destructive operations, history rewrites, deleting data, changing global configuration or using services that could incur costs, including AWS. Explain scope, cost and recovery options first. Verify the destination and authorization before publication.

## Before every commit

Activate the documented development environment. Stage only intended paths and run all checks from the repository root.

```sh
git status --short --branch
git diff --cached --check
git diff --cached
python -m pip check
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Review the staged content for sensitive information and run any additional checks required by affected components. Fix failures at their cause. Never hide them by weakening tests, removing assertions, skipping cases or disabling checks. If a test contract legitimately changes, document why and preserve equivalent regression coverage. Disclose blocked checks and rerun them before publication. Verify CI for the exact published commit and report remaining work.
