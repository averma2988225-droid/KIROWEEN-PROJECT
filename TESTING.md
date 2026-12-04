# Testing Lazarus

Install development dependencies and run:

```powershell
pytest -q
```

The suite covers oracle comparison, probe identity and manual probes, receipts, codemods, requirements handling, archive safety, sandbox command construction, and viewer JavaScript syntax.

The historical-environment end-to-end test is opt-in because it needs `uv`, network access, and Python package resolution:

```powershell
$env:LAZARUS_E2E = "1"
pytest -q
```

Docker security integration tests require Docker Desktop to be running. Unit tests mock Docker interactions and verify that network, filesystem, privilege, process, memory, CPU, and cleanup flags are requested. If Docker is unavailable, Lazarus must fail closed rather than use process mode.

Generated probes are deterministic for a recorded seed and configuration. Set B uses a separate recorded seed and is scored independently from diagnostic set A. Failing JSON-compatible set-A inputs are deterministically minimized and stored in the receipt. These are evidence over tested inputs, not formal equivalence proofs.
