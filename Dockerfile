FROM node:22.23.4-slim AS miniapp

WORKDIR /miniapp

COPY miniapp/package.json miniapp/package-lock.json ./

RUN npm ci --no-audit --no-fund

COPY miniapp ./

RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

WORKDIR /opt/compono-shop

COPY pyproject.toml uv.lock ./

RUN uv sync --locked --no-dev --no-cache --compile-bytecode \
    && find .venv -type d -name "__pycache__" -exec rm -rf {} + \
    && rm -rf .venv/lib/python3.12/site-packages/pip* \
    && rm -rf .venv/lib/python3.12/site-packages/setuptools* \
    && rm -rf .venv/lib/python3.12/site-packages/wheel*

FROM python:3.12.16-slim-trixie AS final

RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/compono-shop

ARG BUILD_TIME
ARG BUILD_BRANCH
ARG BUILD_COMMIT
ARG BUILD_TAG

ENV BUILD_TIME=${BUILD_TIME}
ENV BUILD_BRANCH=${BUILD_BRANCH}
ENV BUILD_COMMIT=${BUILD_COMMIT}
ENV BUILD_TAG=${BUILD_TAG}

COPY --from=builder /opt/compono-shop/.venv /opt/compono-shop/.venv

ENV PATH="/opt/compono-shop/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/opt/compono-shop

COPY ./src ./src
COPY ./estimand_sdk ./estimand_sdk
COPY ./assets /opt/compono-shop/assets.default
COPY --from=miniapp /miniapp/dist ./miniapp/dist
COPY ./docker-entrypoint.sh ./docker-entrypoint.sh

RUN chmod +x ./docker-entrypoint.sh

CMD ["./docker-entrypoint.sh"]
