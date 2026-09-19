FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends calculix-ccx=2.20-1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
ENV OMP_NUM_THREADS=1
ENTRYPOINT ["ccx"]
