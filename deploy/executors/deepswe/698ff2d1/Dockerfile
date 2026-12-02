ARG RUNNER_BASE=autoeval/r13-harbor:container-fix-offline-shared-uid
FROM autoeval/deepswe:offline-e968d1b-issue38-v1 AS offline
FROM ${RUNNER_BASE}

ENV HARBOR_ROOT=/opt/autoeval-harbor-093778bf

# Keep the R13 runner, AISBench checkout and Harbor source used by this template.
COPY --from=offline /opt/autoeval/miniswe-wheels /opt/autoeval/miniswe-wheels
COPY deepswe/e968d1b/offline_agent.py /opt/autoeval-harbor-093778bf/src/harbor/agents/installed/autoeval_offline.py
COPY deepswe/e968d1b/patch_runner.py /opt/autoeval/patch_runner.py
RUN set -eu; \
    chmod 0644 /opt/autoeval-harbor-093778bf/src/harbor/agents/installed/autoeval_offline.py; \
    factory=/opt/autoeval-harbor-093778bf/src/harbor/agents/factory.py; \
    grep -Fq 'harbor.agents.installed.deepswe_offline_agent:OfflineMiniSweAgent' "$factory"; \
    sed -i 's/harbor.agents.installed.deepswe_offline_agent:OfflineMiniSweAgent/harbor.agents.installed.autoeval_offline:OfflineMiniSweAgent/' "$factory"; \
    /opt/venvs/harbor/bin/python /opt/autoeval/patch_runner.py /benchmark/ais_bench/benchmark/runners/harbor_runner.py

# The Agent domain must also resolve inside Harbor's restricted trial network.
COPY harbor/harbor_model_network.py /opt/autoeval-harbor-093778bf/src/harbor/
COPY harbor/install-model-host-mapping.sh /opt/autoeval/install-model-host-mapping.sh
RUN chmod 0644 /opt/autoeval-harbor-093778bf/src/harbor/harbor_model_network.py \
    && docker_env=/opt/autoeval-harbor-093778bf/src/harbor/environments/docker/docker.py \
    && grep -Fq 'self._model_phase_policies = tuple(phase_network_policies)' "$docker_env" \
    && grep -Fq 'model_host_mapping(self._model_phase_policies)' "$docker_env" \
    && /opt/venvs/harbor/bin/python -c 'import harbor.harbor_model_network; from harbor.agents.installed.autoeval_offline import OfflineMiniSweAgent'
ARG DEEPSWE_MODEL_ORIGIN=""
ENV AE_DEEPSWE_MODEL_ORIGIN=$DEEPSWE_MODEL_ORIGIN
