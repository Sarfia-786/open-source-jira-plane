FROM golang:1.27.5-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /plane-proxy .

FROM alpine:3.23
COPY --from=build /plane-proxy /usr/local/bin/plane-proxy
USER 65532:65532
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s CMD if [ -n "$PROXY_TLS_CERT" ]; then wget --no-check-certificate -qO /dev/null "https://127.0.0.1:${PROXY_PORT:-8080}/healthz"; else wget -qO /dev/null "http://127.0.0.1:${PROXY_PORT:-8080}/healthz"; fi
ENTRYPOINT ["/usr/local/bin/plane-proxy"]
