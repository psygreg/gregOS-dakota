---
name: dakota-ci
description: Diagnose or change Dakota validation, build, publish, e2e, cache, remote-execution, and architecture workflows.
metadata:
  context7-sources:
    - /apache/buildstream
---

# Dakota CI

Workflow YAML in `.github/workflows/` is the current source of truth. Do not rely on historical runbooks when the workflow says something different.

## When to Use

- Modifying or debugging GitHub Actions workflows in `.github/workflows/`
- Diagnosing runner startup, syntax, matrix, or permission failures
- Changing build, publish, or validation triggers and artifact flows
- Investigating remote CAS caching or remote execution integration

## When NOT to Use

- Stable promotion, image signing, cosign attestation, or rollback → load `dakota-release`
- BST element syntax or internal build errors → load `dakota-buildstream`
- Reviewing PRs and issue management → load `dakota-review`

## Core Process

1. **Route the Workflow**: Identify the failing workflow:
   - `validate.yml`: PR graph checks and patch drift
   - `update-sources.yml`: weekly fork source/boot-pin refresh with invariant and graph guards
   - `build.yml` / `build-aarch64.yml`: Remote execution x86/ARM builds into CAS
   - `publish.yml`: CAS artifact checkout, squashing, tagging, signing
   - `build-iso.yml`: Weekly `dakota-nvidia:testing` (`bluefin-testing-x86_64.iso`) and manual `stable` (`bluefin-stable-x86_64.iso`) live ISO build, QEMU smoke-boot, and R2 rotation
   - `e2e.yml`: Manual testsuite dispatch against published images
2. **Inspect at Run SHA**: Read the workflow YAML at the exact commit that executed.
3. **Isolate Root Cause**: Distinguish syntax/permission failure (zero jobs run), source fetch failure, remote CAS cache failure, or BST compilation error.
4. **Enforce Least Privilege**: Ensure workflow caller permissions strictly match what reusable workflows demand.
5. **Validate Locally**: Run `just validate` before submitting.


## Invariants

- **Third-Party Actions**: Pin all third-party actions to full 40-character commit SHAs with an inline version comment. `projectbluefin/actions@v1` is an intentional managed-tag exception.
- **Build vs Publish Separation**: `build.yml` writes artifacts to the remote CAS; `publish.yml` only exports artifacts already present in the CAS for that exact resolved SHA.
- **e2e Workflow Gate**: `e2e.yml` runs only via `workflow_dispatch` against an already-published tag. It does **not** gate PRs.
- **Atomic Matrices**: Do not cancel or serialize matrix siblings (the `standard` and `gaming` jobs in `build`, `pr-image` and `publish-image`) without explicit human approval. Each job covers two variants, so a job's result alone does not show which of its images built or published; read the step logs and the publish job summary.
- **Cancelled Runs Require Builder Teardown**: GitHub cancellation kills the job shell, not processes already running in the privileged `harpy-builder` container. A `cancelled()` step restarts that container before cache pruning/cleanup so orphaned `bst`/`podman`/`chunkify` processes die; pruning still runs on `always()` so failed or cancelled runs do not leave stale artifact refs to accumulate.
- **Shared Podman Store, No Concurrent Prune**: The single build/export/chunkify pipeline owns the rootful Podman store. Never call global `podman image prune` inside the pipeline; prune only in the workflow's post-pipeline prune step after all exports, chunkifies and lints finish.
- **Explicit Server Elements**: Desktop and server are separate top-level OCI elements (`oci/bluefin.bst`, `oci/bluefin-nvidia.bst`, `oci/bluefin-server.bst`, `oci/bluefin-server-nvidia.bst`) sharing common stacks; do not reintroduce a global `server` BuildStream option. Build all four targets in one `just bst build` invocation so shared elements and boot layers resolve once, and prefetch sources once for the union graph before building.
- **No `tee` in Runner/Builders**: Current Ubuntu 26.04 runner and builder images ship uutils `tee` 0.10.0, which panics when input and output pipe capacities differ (`assertion ... 2nd pipe should have enough spare`). Stream pipeline logs through `scripts/ci_tee.py` (or plain redirection) instead of `| tee`; `scripts/test_build_pipeline.py` guards this.
- **Truth in Reporting**: Never report CI as green while workflows are pending, queued, or skipped.
- **A Failed Track Freezes One Pin Silently**: `update-sources.yml` tolerates per-element failures — the element keeps its current pin and `update_sources.py` restores its file while every other element ships; the workflow still commits successful updates and then fails the run so the failed target is visible in the log. Nothing else advances that pin, so an obsolete local patch can stall an element for weeks. On a red weekly run, reconcile that element's patch (refresh it, or delete it when upstream adopted its content) instead of waiting for the next run.
- **Fork Guards Before Auto-Commit**: `update-sources.yml` only commits `elements/**` and `pin/upstream-boot.env`; `scripts/check_image_invariants.py`, `just validate` and the fork regression tests must pass first. Never relax the invariant checker or the path allowlist to make an upstream update land — fix the overlay or pin the conflicting element instead. Nix/Home Manager and firmware updates stay user-controlled.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I will add `e2e.yml` to PR checks so we catch regressions earlier." | PRs do not push images to GHCR. Running e2e on a PR tests a stale public tag, not the PR. |
| "A commit SHA is overkill; a version tag like `@v2` is fine." | Tags are mutable. Security policy requires 40-character commit SHAs for third-party actions. |
| "CI is basically green, only one matrix variant is still running." | All matrix siblings must complete. Partial runs leave broken variant pairs. |

## Red Flags

- Unpinned third-party actions (using `@v1`, `@main` instead of SHA)
- Adding `e2e.yml` as a required pull-request status check
- Modifying release gates or promotion steps in `build.yml` or `publish.yml`
- Asserting CI passed when checks are still in progress

## Verification

- [ ] `just validate` passes

- [ ] All modified workflow files pass YAML linting and schema validation
- [ ] Third-party actions are pinned to full commit SHAs with version comments
- [ ] PR description specifies local checks run vs CI status

## References

- [`docs/ci.md`](../../../docs/ci.md)
- [`.github/workflows/`](../../../.github/workflows/)
- [`Justfile`](../../../Justfile)
