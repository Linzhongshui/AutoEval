FROM autoeval/deepswe:offline-e968d1b-issue38-v1 AS offline
FROM autoeval/r13-harbor:container-fix-offline-shared-uid

# Keep the R13 runner, AISBench checkout and Harbor source used by this template.
COPY --from=offline /opt/autoeval/miniswe-wheels /opt/autoeval/miniswe-wheels
COPY deepswe/e968d1b/offline_agent.py /opt/autoeval-harbor-f59cb89/src/harbor/agents/installed/autoeval_offline.py
COPY deepswe/e968d1b/patch_runner.py /opt/autoeval/patch_runner.py
RUN set -eu; \
    chmod 0644 /opt/autoeval-harbor-f59cb89/src/harbor/agents/installed/autoeval_offline.py; \
    factory=/opt/autoeval-harbor-f59cb89/src/harbor/agents/factory.py; \
    grep -Fq 'harbor.agents.installed.mini_swe_agent:MiniSweAgent' "$factory"; \
    sed -i 's/harbor.agents.installed.mini_swe_agent:MiniSweAgent/harbor.agents.installed.autoeval_offline:OfflineMiniSweAgent/' "$factory"; \
    /opt/venvs/harbor/bin/python /opt/autoeval/patch_runner.py /benchmark/ais_bench/benchmark/runners/harbor_runner.py

# The Agent domain must also resolve inside Harbor's restricted trial network.
COPY harbor/harbor_model_network.py /opt/autoeval-harbor-f59cb89/src/harbor/
COPY harbor/install-model-host-mapping.sh /opt/autoeval/install-model-host-mapping.sh
RUN chmod 0644 /opt/autoeval-harbor-f59cb89/src/harbor/harbor_model_network.py \
    && sh /opt/autoeval/install-model-host-mapping.sh
ARG DEEPSWE_MODEL_ORIGIN=""
ENV AE_DEEPSWE_MODEL_ORIGIN=$DEEPSWE_MODEL_ORIGIN
