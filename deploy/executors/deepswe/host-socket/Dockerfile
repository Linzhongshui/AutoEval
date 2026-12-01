ARG BASE
FROM ${BASE}
ARG TASKS
ARG WHEELHOUSE
RUN test "${TASKS#/}" != "$TASKS" && test "${WHEELHOUSE#/}" != "$WHEELHOUSE" && \
    mkdir -p /data/deep-swe /acceptance && \
    ln -s "$TASKS" /data/deep-swe/tasks && \
    ln -s "$WHEELHOUSE" /acceptance/deepswe-lite-wheelhouse-20261120
COPY --chmod=755 docker /opt/autoeval-r13/bin/docker
ENV PATH="/opt/autoeval-r13/bin:${PATH}"
