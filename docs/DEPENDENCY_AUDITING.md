# Dependency auditing and release reproducibility

The Python requirements use lower bounds, so two installations can resolve different
versions. CI audits its own freshly resolved Python environment on pushes, pull
requests and weekly
with pip-audit; it does not establish the safety of a previously built release, or
cover GTK, libadwaita, FFmpeg and other OS packages.

Dependabot checks Python manifests weekly after its configuration reaches the default
branch. Repository or organization settings must separately enable Dependabot alerts
and security updates.

## Proposed release policy (not yet adopted)

Choose a lock or constraints tool and approve it before changing release inputs.
For each supported Python, OS and architecture, resolve runtime, build and transitive
dependencies in a clean environment, record the tool and interpreter versions, and
retain a platform-specific, reviewed lock or constraints file with artifact hashes
where supported. Build and test from that exact environment; repeat the resolution
and compare results before release. Audit that same installed environment and retain
the report with the release. A clean audit is a point-in-time result, not a guarantee.

Review dependency updates regularly and before each release. Check yt-dlp frequently:
YouTube changes can require a prompt update, so reproduce downloads against a
separately authorized live-service test before releasing an update. Rebuild and
reaudit after changing a pin; never assume old pins remain safe or functional.

Record the distribution and versions of GTK, libadwaita, PyGObject, FFmpeg and
their system dependencies in release evidence. Monitor the distribution's security
advisories and use its supported package audit tools; Python-only scanners do not
cover those packages. Record the source and versions of bundled binaries separately.

## Current verification gaps

No lock tool has been selected, no clean release environment has been resolved,
and the actual release environment has not been audited as part of this phase.
No vulnerability-free claim follows from the existing CI configuration.
