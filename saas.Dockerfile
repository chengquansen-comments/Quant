FROM node:22-alpine AS frontend-builder

WORKDIR /src/web-frontend
COPY web-frontend/package.json web-frontend/package-lock.json ./
RUN npm ci
COPY web-frontend/ ./
RUN npm run build

FROM golang:1.26.3 AS go-builder

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
COPY internal ./internal
COPY doc.go ./
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/saas ./cmd/saas

FROM alpine:3.22

RUN apk add --no-cache ca-certificates tzdata

WORKDIR /app
COPY --from=go-builder /out/saas /app/saas
COPY config.yaml /app/config.yaml
COPY data /app/data
COPY --from=frontend-builder /src/web-frontend/dist /app/web-frontend/dist

EXPOSE 8080

CMD ["/app/saas"]
