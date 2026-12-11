import assert from "node:assert/strict";
import {test} from "node:test";
import {nativeTransport} from "../communication/native_transport.mjs";
import {runScheduledTick} from "../communication/scheduled_runner.mjs";

const plan = "6b1a924b-f140-83e8-a510-c2ab829428cb";
const target = "01a2602a-0b3d-74d3-8832-9cb1c1ceae3d";
const originalSender = "01a26087-8a73-74f2-8cf0-a649fcd2c42b";
const currentSender = "01a2627b-b20e-7652-b725-57340806e16d";
const input = "Review ready. request_id=qcl-test";
const options = {workdir: "H:/test", stateDir: "H:/test/state"};

test("the disabled schedule never loads or sends any conversation", async () => {
  const tools = {
    async exec_command({cmd}) {
      assert.match(cmd, / scan /);
      return {exit_code: 0, output: '{"pilot":{"status":"DISABLED"}}'};
    },
    async mcp__codex_app__read_thread() { assert.fail("unexpected native tool call"); },
    async mcp__codex_app__send_message_to_thread() { assert.fail("unexpected native send"); },
  };
  assert.deepEqual(await runScheduledTick(tools, nativeTransport, options),
                   {pilot: {status: "DISABLED", error: undefined}});
});

test("the next scheduler thread matches a delivery made by the original thread", async () => {
  const actionLog = [];
  const row = {request: "qcl-test", state: "SENDING", sender: originalSender, envelope: {prompt: input}};
  const route = {planning_conversation: plan, execution_conversation: target};
  const conversation = [{id: "native-turn", startedAt: 1, items: [
    {type: "functionCallOutput", namespace: "codex_app", name: "send_message_to_thread",
     output: {text: `<codex_delegation><source_thread_id>${originalSender}</source_thread_id><input>${input}</input></codex_delegation>`}},
    {type: "agentMessage", text: "ACK qcl-test", id: "native-ack"},
  ]}];
  const tools = {
    async exec_command({cmd}) {
      if (cmd.includes("CODEX_THREAD_ID")) return {exit_code: 0, output: currentSender};
      const [, operation, hex] = / (\w+) ([a-f0-9]+)$/i.exec(cmd);
      const args = JSON.parse(Buffer.from(hex, "hex").toString());
      actionLog.push([operation, args]);
      const response = operation === "scan" ? {status: "SCANNED", route, outbox: [row]} : {status: "OK"};
      return {exit_code: 0, output: JSON.stringify({pilot: response})};
    },
    async mcp__codex_app__read_thread({threadId}) {
      return {structuredContent: {
        thread: {id: threadId, kind: threadId === target ? "codex" : "chatgpt", status: {type: "idle"}},
        turns: threadId === target ? conversation : [],
      }};
    },
    async mcp__codex_app__send_message_to_thread() { assert.fail("recovery cannot send again"); },
  };
  const result = await runScheduledTick(tools, nativeTransport, options);
  assert.equal(result.pilot.checks[0].status, "ACKNOWLEDGED");
  assert.deepEqual(actionLog.filter(([operation]) => operation === "event").map(([, args]) => [args.event, args.sender]),
                   [["delivery", originalSender], ["ack", originalSender]]);
});

test("the scheduler reserves a new notice and records one native send and exact ACK", async () => {
  const events = [];
  const row = {request: "qcl-test", state: "QUEUED", envelope: {prompt: input}};
  const route = {planning_conversation: plan, execution_conversation: target};
  const turns = [];
  const tools = {
    async exec_command({cmd}) {
      if (cmd.includes("CODEX_THREAD_ID")) return {exit_code: 0, output: currentSender};
      const [, operation, hex] = / (\w+) ([a-f0-9]+)$/i.exec(cmd);
      const args = JSON.parse(Buffer.from(hex, "hex").toString());
      const responses = {
        scan: {status: "SCANNED", route, outbox: [row]},
        reserve: {status: "SEND_ONCE"},
        capability: {status: "OK"},
        event: {status: "OK"},
      };
      if (operation === "event") events.push(args.event);
      return {exit_code: 0, output: JSON.stringify({pilot: responses[operation]})};
    },
    async mcp__codex_app__read_thread({threadId}) {
      return {structuredContent: {
        thread: {id: threadId, kind: threadId === target ? "codex" : "chatgpt", status: {type: "notLoaded"}},
        turns: threadId === target ? turns : [],
      }};
    },
    async mcp__codex_app__send_message_to_thread({threadId, hostId, prompt}) {
      assert.equal(threadId, target);
      assert.equal(hostId, "local");
      assert.equal(prompt, input);
      events.push("native-send");
      turns.push({id: "native-turn", items: [
        {type: "functionCallOutput", namespace: "codex_app", name: "send_message_to_thread",
         output: {text: `<codex_delegation><source_thread_id>${currentSender}</source_thread_id><input>${input}</input></codex_delegation>`}},
        {type: "agentMessage", text: "ACK qcl-test", id: "native-ack"},
      ]});
      return {structuredContent: {threadId}};
    },
  };
  const result = await runScheduledTick(tools, nativeTransport, options);
  assert.deepEqual(events, ["native-send", "accepted", "delivery", "ack"]);
  assert.equal(result.pilot.checks.at(-1).status, "ACKNOWLEDGED");
});
