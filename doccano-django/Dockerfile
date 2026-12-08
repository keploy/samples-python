# Thin wrapper around doccano's official backend image at the version
# this sample tracks. Pinning here (rather than in each lane script
# under keploy/integrations / keploy/enterprise) means a future
# doccano release that changes the bug-triggering shape is a one-line
# retag in this repo, not a hunt across the CI tree.
#
# Upstream tag: doccano/doccano:backend is a ROLLING tag that upstream
# rebuilds daily from master, so it is pinned by digest below. On
# 2026-12-08 the tag moved to a Django 6.1 build that requires
# PostgreSQL 15 or later and crashes against this sample's postgres 13.3.
# The pinned digest is the last build before that change: upstream
# revision af633bd894 (v1.8.5 plus 21 commits, built 2026-12-07),
# Python 3.10, Django 4.2.27. Move to a newer digest only together with
# postgres 15, and only after the record/replay lane still reproduces the
# polymorphic `resourcetype` bug it exists for (keploy/integrations#177).
#
# v1.8.5 was the version exercised on keploy/enterprise pipeline 3556
# (PR #1889) and pipeline 3572 (PR #1964 minimal repro) where the
# bug originally manifested.
FROM doccano/doccano:backend@sha256:d667c1d7fd3353098ffd1aa78c8d67348ffba9619f2638bd83db58faad4b5db5

USER root
COPY doccano-entrypoint.sh /opt/bin/doccano-keploy-entrypoint.sh
RUN chmod +x /opt/bin/doccano-keploy-entrypoint.sh
USER doccano

ENTRYPOINT ["/opt/bin/doccano-keploy-entrypoint.sh"]
