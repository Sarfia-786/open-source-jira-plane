# MinIO RELEASE.2025-10-15T17-29-55Z. The former Docker Hub repository
# is unavailable. Build the same upstream commit for Compose and CI.
FROM golang:1.27.5-alpine AS build
WORKDIR /src
RUN apk add --no-cache git
RUN git init -q && git remote add origin https://github.com/minio/minio.git \
    && git fetch --depth 1 origin 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a \
    && git checkout --detach FETCH_HEAD
RUN CGO_ENABLED=0 go build -mod=readonly -trimpath -ldflags="-s -w" -o /minio .

FROM alpine:3.23
COPY --from=build /minio /usr/local/bin/minio
EXPOSE 9000
ENTRYPOINT ["/usr/local/bin/minio"]
CMD ["server", "/export"]
