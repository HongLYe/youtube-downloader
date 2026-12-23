# Dependency auditing

CI audits the installed Python runtime and build dependencies with pip-audit on
pushes, pull requests, and weekly. Dependabot checks Python manifests for updates
weekly after its configuration reaches the default branch. Repository or
organization settings must separately enable Dependabot alerts and security updates.

GTK, libadwaita, PyGObject, and FFmpeg installed by the operating system are not
covered by pip-audit. Keep them updated through the distribution's package
manager and consult its security advisories. Python dependencies use minimum
versions, so CI audits the versions resolved for that run, not every installation.
