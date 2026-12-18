# The A14 image (scripts/a14/Dockerfile) plus the pinned contract requirements that CI installs: the editor server has
# imported `cryptography` since command binding 2.26.0, which the A14 image predates. Build context: a tar holding only
# this file and requirements-contracts.txt (see run.ps1 -Build). Packages are installed here, never during a run.
ARG BASE=tyr-a14:20261218
FROM ${BASE}
COPY requirements-contracts.txt /tmp/requirements-contracts.txt
RUN pip install --no-cache-dir -r /tmp/requirements-contracts.txt && rm /tmp/requirements-contracts.txt
