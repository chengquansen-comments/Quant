// Run with the documented desktop tools supplied by the calling Codex host.
export function nativeTransport(tools, {sourceThreadId, allowUnloaded = false} = {}) {
  async function readResponse(target, turnLimit = 5) {
    const result = await tools.mcp__codex_app__read_thread({
      threadId: target.conversation_id,
      ...(target.codex_thread_id ? {hostId: "local"} : {}),
      turnLimit,
      itemLimit: target.platform === "codex" ? 100 : 24,
      includeOutputs: target.platform === "codex",
      maxOutputCharsPerItem: 12000,
    });
    if (result.isError) throw new Error("native thread read failed");
    const response = result.structuredContent ?? JSON.parse(result.content[0].text);
    if (response.thread.id !== target.conversation_id || response.thread.kind !== target.platform) {
      throw new Error("native thread identity differs from the registry");
    }
    return response;
  }

  function findDelivery(response, prompt) {
    if (response.thread.kind === "codex" && !sourceThreadId) {
      throw new Error("sourceThreadId is required to match a Codex delegation");
    }
    return response.turns.find(turn => turn.items.some(item => {
      if (response.thread.kind !== "codex") {
        return item.type === "userMessage" &&
          item.content?.some(part => part.type === "text" && part.text === prompt);
      }
      if (item.type !== "functionCallOutput" || item.namespace !== "codex_app" ||
          item.name !== "send_message_to_thread" || typeof item.output?.text !== "string") {
        return false;
      }
      const delegation = /^<codex_delegation>\s*<source_thread_id>([0-9a-f-]{36})<\/source_thread_id>\s*<input>([\s\S]*)<\/input>\s*<\/codex_delegation>$/.exec(item.output.text);
      return delegation?.[1] === sourceThreadId && delegation[2] === prompt;
    }));
  }

  return {
    async probe_capability(target) {
      const response = await readResponse(target, 1);
      return {thread_id: response.thread.id, state: response.thread.status.type, can_read: true};
    },
    async resolve_target(target) {
      return (await readResponse(target, 1)).thread;
    },
    async send_message(target, prompt) {
      const before = await readResponse(target);
      const existing = findDelivery(before, prompt);
      if (existing) return {thread_id: before.thread.id, status: "ALREADY_OBSERVED", turn_id: existing.id};
      const status = before.thread.status.type;
      if (status !== "idle" && !(allowUnloaded && status === "notLoaded")) {
        return {thread_id: before.thread.id, status: "TARGET_BUSY_OR_UNVERIFIED"};
      }
      const result = await tools.mcp__codex_app__send_message_to_thread({
        threadId: target.conversation_id,
        ...(target.codex_thread_id ? {hostId: "local"} : {}),
        prompt,
      });
      if (result.isError) return {status: "SEND_UNCONFIRMED"};
      const response = result.structuredContent ?? JSON.parse(result.content[0].text);
      if (response.threadId !== target.conversation_id) throw new Error("native acceptance has wrong thread");
      return {thread_id: response.threadId, status: "TRANSPORT_ACCEPTED"};
    },
    async verify_delivery(target, prompt) {
      const response = await readResponse(target);
      const turn = findDelivery(response, prompt);
      return turn
        ? {status: "DELIVERED", thread_id: response.thread.id, turn_id: turn.id, at: turn.startedAt,
           turn_status: turn.status, reply_observed: turn.items.some(item => item.type === "agentMessage")}
        : {status: "UNCONFIRMED", thread_id: response.thread.id};
    },
    async read_ack(target, turnId, requestId, {exact = false} = {}) {
      const response = await readResponse(target);
      const turn = response.turns.find(item => item.id === turnId);
      const ack = turn?.items.find(item => item.type === "agentMessage" &&
        (exact ? item.text?.split(/\r?\n/).some(line => line.trim() === `ACK ${requestId}`)
          : item.text?.includes(requestId)));
      return ack ? {status: "ACKNOWLEDGED", reply_id: ack.id} : {status: "UNCONFIRMED"};
    },
    async check_running(target) {
      const response = await readResponse(target, 1);
      return response.thread.status.type;
    },
    read_response: readResponse,
    cancel_if_supported() {
      return {status: "UNSUPPORTED"};
    },
  };
}
