FROM python:3.12-slim

# git: fetch the pinned commit + apply the oracle patch; less: needed by click's pager tests
RUN apt-get update \
 && apt-get install -y --no-install-recommends git less ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Check out EXACTLY the recorded base commit (shallow: no upstream history, so
# the future implementation of the feature cannot be looked up via `git log`).
RUN git init -q . \
 && git remote add origin https://github.com/pallets/click.git \
 && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git checkout -q FETCH_HEAD \
 && git config --global --add safe.directory /app \
 && git config --global user.email "agent@example.com" \
 && git config --global user.name "agent"

RUN pip install --no-cache-dir -e . "pytest==9.2.0"
