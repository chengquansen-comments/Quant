---
name: deployment-ops-expert
description: Use when working on QuantSaaS runtime setup, local toolchains, Docker assets, environment variables, deployment topology, process lifecycle, or operational hardening for SaaS, Lab, and LocalAgent.
---

# QuantSaaS Deployment And Ops Expert

## Use This Skill For

- local environment bootstrapping
- Docker and compose configuration
- runtime config and environment variable handling
- process lifecycle, graceful shutdown, and operational checks

## Working Rules

1. Keep secrets in environment variables or local agent config only.
2. Respect physical deployment boundaries across SaaS, Lab, and Agent.
3. Favor reproducible local setup with explicit commands and paths.
4. Validate graceful shutdown and reconnect assumptions against the architecture docs.
5. Keep production images minimal and avoid bundling unnecessary tools.

## Review Checklist

- Are secrets kept out of source control and SaaS persistence?
- Does the deployment plan respect `app_role` behavior?
- Can the service start, stop, and reconnect cleanly?
- Are operational commands and config paths explicit?
