---
name: quant-communication-layer
description: Register or operate a Quant Research Hub project's GitHub Task and Review handoffs between its existing Planning and Codex Execution conversations. Use for routing, scheduled delivery, receipt reconciliation, or project pause and resume.
---

# Quant Communication Layer

Use [the v1.0 runbook](../../../research_hub/communication/watch_runbook.md) for enrollment and operations. Register the GitHub repository, research branch, and the existing Planning and Execution conversation IDs in the trusted local route file. Check both native routes before activating that project.

The desktop scheduler runs one bounded scan at a time. The first scan sets a baseline at the live branch head. Later scans discover additions to `research_hub/inbox/`, validate immutable originals, and record native delivery and GitHub consumption independently. Existing Codex-to-Planning review handoffs stay on the project's established path.

When Codex has sent a reserved request to Planning and is waiting in the current turn, immediately start `python -B -m research_hub.operations await <request_id>`. The command checks that one GitHub receipt on the active-wait cadence.

Only activate a schedule or project after the user authorizes its target, budgets, and cadence. Use the project ledger to inspect a request before sending or retrying. When a native call may already have reached the target, reconcile the existing request against its saved sender and target. A consumed Review with `next_task=null` ends that research cycle.
