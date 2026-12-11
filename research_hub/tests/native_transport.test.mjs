import assert from "node:assert/strict";
import {test} from "node:test";
import {nativeTransport} from "../communication/native_transport.mjs";

const sourceThreadId = "01a26087-8a73-74f2-8cf0-a649fcd2c42b";
const target = {conversation_id: "01a2602a-0b3d-74d3-8832-9cb1c1ceae3d",
                codex_thread_id: "01a2602a-0b3d-74d3-8832-9cb1c1ceae3d", platform: "codex"};
const prompt = "[ACK_TEST] 请只回复 ACK。\nrequest_id=test-delivery";
const userMessage = {type: "userMessage", content: [{type: "text", text: prompt}]};

function delegation(source = sourceThreadId, input = prompt) {
  return {type: "functionCallOutput", namespace: "codex_app", name: "send_message_to_thread",
          output: {text: `<codex_delegation>
  <source_thread_id>${source}</source_thread_id>
  <input>${input}</input>
</codex_delegation>`}};
}

function readTools(destination, items) {
  return {
    async mcp__codex_app__read_thread(args) {
      if (destination.platform === "codex") assert.equal(args.includeOutputs, true);
      return {structuredContent: {
        thread: {id: destination.conversation_id, kind: destination.platform, status: {type: "idle"}},
        turns: [{id: "test-turn", startedAt: 1, status: "completed", items}],
      }};
    },
    async mcp__codex_app__send_message_to_thread() {
      assert.fail("an observed delivery must not be sent again");
    },
  };
}

test("Codex matches the native delegation, and suppresses a duplicate send", async () => {
  const transport = nativeTransport(readTools(target, [delegation()]), {sourceThreadId});
  assert.equal((await transport.verify_delivery(target, prompt)).status, "DELIVERED");
  assert.equal((await transport.send_message(target, prompt)).status, "ALREADY_OBSERVED");
});

test("Codex rejects copies, other senders, different inputs and lookalike tool outputs", async () => {
  const items = [
    userMessage,
    delegation(target.conversation_id),
    delegation(sourceThreadId, prompt + " edited"),
    {...delegation(), namespace: "different_tool"},
  ];
  const transport = nativeTransport(readTools(target, items), {sourceThreadId});
  assert.equal((await transport.verify_delivery(target, prompt)).status, "UNCONFIRMED");
  await assert.rejects(nativeTransport(readTools(target, items)).verify_delivery(target, prompt),
                       /sourceThreadId/);
});

test("ChatGPT delivery still matches an exact user message", async () => {
  const chat = {...target, platform: "chatgpt", codex_thread_id: null};
  const transport = nativeTransport(readTools(chat, [
    userMessage, {type: "agentMessage", text: "Task published."},
  ]));
  const receipt = await transport.verify_delivery(chat, prompt);
  assert.equal(receipt.status, "DELIVERED");
  assert.equal(receipt.turn_status, "completed");
  assert.equal(receipt.reply_observed, true);
});
