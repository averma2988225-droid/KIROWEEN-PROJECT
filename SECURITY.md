# Lazarus security model

Lazarus executes code from repositories it analyzes. Treat every analyzed repository as untrusted.

## Execution policy

- Remote repositories require the Docker execution path.
- Process mode is available only when explicitly selected for trusted local fixtures.
- Docker execution uses a disposable image/container, a read-only source mount, a writable temporary filesystem, no network, a non-root UID, dropped capabilities, `no-new-privileges`, PID/memory/CPU limits, and timeout cleanup.
- Docker build failures, daemon failures, timeouts, invalid output, and non-zero exits fail the run; there is no silent process fallback.
- Image construction has a separate trust boundary: Dockerfile/package installation runs in Docker's build environment, with a hard timeout and cleanup, but package install scripts may have build-time network access and root privileges. Do not treat image building as equivalent to the restricted runtime container; use reviewed requirements or a separately hardened builder for hostile dependencies.

## Limits

Docker integration requires a running Docker daemon. The project does not claim that Python-level monkeypatches are a security boundary. Do not expose a host with credentials or sensitive mounts to process-mode analysis.

Archive extraction enforces commit pinning, path traversal checks, symlink rejection, file-count, expanded-size, individual-file, and compression-ratio limits.
