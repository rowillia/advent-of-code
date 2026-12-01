ARG VARIANT="3.15"
ARG UV_VERSION=0.13.10

FROM ghcr.io/astral-sh/uv:$UV_VERSION AS uv
FROM mcr.microsoft.com/vscode/devcontainers/python:${VARIANT}

ENV PYTHONDONTWRITEBYTECODE=True
ENV PYTHONUNBUFFERED=True
ENV UV_LINK_MODE=copy

COPY --from=uv --chown=vscode: /uv /uvx /bin/

# Anthropic CLI (`ant`), used for `ant auth login`.
ARG ANT_VERSION=2.15.0
RUN curl -fsSL -o /tmp/ant.tar.gz \
        "https://github.com/anthropics/anthropic-cli/releases/download/v${ANT_VERSION}/ant_${ANT_VERSION}_linux_$(dpkg --print-architecture).tar.gz" \
    && tar -xzf /tmp/ant.tar.gz -C /usr/local/bin ant \
    && rm /tmp/ant.tar.gz \
    && ant --version
