// The desktop automation supplies the native tools and the Python watcher owns persistent state.
export async function runScheduledTick(tools, nativeTransport, {workdir, config, stateDir}) {
  const quote = value => "'" + value.replaceAll("'", "''") + "'";
  const encode = value => encodeURIComponent(JSON.stringify(value)).replace(/%([\da-f]{2})|./gi,
    (part, byte) => byte ?? part.charCodeAt(0).toString(16).padStart(2, "0"));

  async function execute(cmd) {
    const result = await tools.exec_command({cmd, workdir, max_output_tokens: 50000, yield_time_ms: 1000});
    let output = result.output;
    let current = result;
    while (current.session_id !== undefined) {
      current = await tools.write_stdin({session_id: current.session_id, chars: "", yield_time_ms: 5000,
                                        max_output_tokens: 50000});
      output += current.output;
    }
    if (current.exit_code !== 0) throw new Error(output.trim());
    return output.trim();
  }

  async function watcher(command, data = {}) {
    const prefix = config ? `--config ${quote(config)} ` : "";
    return JSON.parse(await execute(
      `python -B -m research_hub.communication.watcher ${prefix}--state-dir ${quote(stateDir)} ${command} ${encode(data)}`
    ));
  }

  const projects = await watcher("scan");
  const summary = {};
  for (const [project, entry] of Object.entries(projects)) {
    if (entry.status !== "SCANNED" || entry.paused) {
      summary[project] = {status: entry.paused ? "PAUSED" : entry.status, error: entry.error};
      continue;
    }
    const route = entry.route;
    const execution = {platform: "codex", conversation_id: route.execution_conversation,
                       codex_thread_id: route.execution_conversation};
    const planningPlatform = route.planning_platform ?? "chatgpt";
    const planning = {platform: planningPlatform, conversation_id: route.planning_conversation,
                      codex_thread_id: planningPlatform === "codex" ? route.planning_conversation : null};
    const diagnostics = [];
    const report = (status, request) => diagnostics.push({status, ...(request ? {request} : {})});
    const transport = sender => nativeTransport(tools, {sourceThreadId: sender, allowUnloaded: true});
    const incoming = new Set(["SENDING", "ACCEPTED", "DELIVERED"]);
    async function record(event, row, sender, fields = {}) {
      const {status, error} = (await watcher("event", {project, request: row.request, sender, event, ...fields}))[project];
      if (status !== "OK") throw new Error(error ?? status);
    }

    async function reconcile(row, sender) {
      const adapter = transport(sender);
      const delivery = await adapter.verify_delivery(execution, row.envelope.prompt);
      if (delivery.status !== "DELIVERED") {
        report(row.overdue ? "DELIVERY_REQUIRES_REVIEW" : delivery.status, row.request);
        return;
      }
      await record("delivery", row, sender, {turn: delivery.turn_id});
      const ack = await adapter.read_ack(execution, delivery.turn_id, row.request, {exact: true});
      if (ack.status === "ACKNOWLEDGED") {
        await record("ack", row, sender, {turn: delivery.turn_id, reply: ack.reply_id});
        report(ack.status, row.request);
      } else {
        report(row.overdue ? "ACK_REQUIRES_REVIEW" : "AWAITING_ACK", row.request);
      }
    }

    async function send(row, sender) {
      const permission = await watcher("reserve", {project, request: row.request, sender});
      const status = permission[project].status;
      if (status !== "SEND_ONCE") {
        report(status, row.request);
        return;
      }
      try {
        const receipt = await transport(sender).send_message(execution, row.envelope.prompt);
        if (receipt.status === "TARGET_BUSY_OR_UNVERIFIED") {
          await record("unsent", row, sender);
        } else if (receipt.status === "TRANSPORT_ACCEPTED") {
          await record("accepted", row, sender, {target: receipt.thread_id});
        } else if (receipt.status === "SEND_UNCONFIRMED") {
          await record("uncertain", row, sender);
        }
        report(receipt.status, row.request);
      } catch (error) {
        await record("uncertain", row, sender);
        throw error;
      }
      await reconcile(row, sender);
    }

    try {
      const adapter = transport();
      const ready = typeof tools.mcp__codex_app__send_message_to_thread === "function" &&
        typeof tools.mcp__codex_app__read_thread === "function";
      if (!ready) throw new Error("native desktop tools are unavailable");
      const [target] = await Promise.all([adapter.probe_capability(execution), adapter.probe_capability(planning)]);
      await watcher("capability", {project, status: "AVAILABLE"});
      for (const row of entry.outbox.filter(row => row.sender &&
        (incoming.has(row.state) || row.state === "CONSUMED" && !row.ack_id))) {
        await reconcile(row, row.sender);
      }
      if (target.state === "idle" || target.state === "notLoaded") {
        const sender = await execute("[Environment]::GetEnvironmentVariable('CODEX_THREAD_ID')");
        if (!/^[a-f0-9-]{36}$/.test(sender)) throw new Error("desktop sender identity is unavailable");
        for (const row of entry.outbox.filter(row => row.state === "QUEUED" || row.state === "RETRY_WAIT")) {
          await send(row, sender);
          const last = diagnostics.at(-1).status;
          if (!["BUDGET_EXHAUSTED", "RETRY_WAIT", "FOREGROUND_WAIT", "EXPIRED", "EXHAUSTED", "CONSUMED"].includes(last)) break;
        }
      } else {
        report("TARGET_BUSY_OR_UNVERIFIED");
      }
      summary[project] = {status: "SCANNED", checks: diagnostics};
    } catch (error) {
      await watcher("capability", {project, status: "UNAVAILABLE"});
      summary[project] = {status: "BLOCKED", error: String(error), checks: diagnostics};
    }
  }
  return summary;
}
