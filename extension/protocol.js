import {adapters} from "./adapters.js";

export const version = 1;
const resourceId = /^[a-f0-9]{32}$/;
const tenantId = /^synthetic-[a-f0-9]{24}$/;
const fingerprint = /^[a-f0-9]{64}$/;
const secretPattern = /^[A-Za-z0-9_-]{43}$/;

function exact(object, keys) {
  return object && typeof object === "object" && !Array.isArray(object) &&
    Object.keys(object).length === keys.length && keys.every(key => Object.hasOwn(object, key));
}

function senderOrigin(sender) {
  const url = new URL(sender.url || "");
  if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port ||
      Number(url.port) < 1024 || url.username || url.password ||
      (sender.origin && sender.origin !== url.origin) || sender.frameId !== 0 || !sender.tab) {
    throw new Error("Open the local Workbench in a top-level tab.");
  }
  return url.origin;
}

function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + canonical(value[key])).join(",") + "}";
  }
  return JSON.stringify(value);
}

export function createConnector(storage, transport = fetch, now = Date.now) {
  let pending = Promise.resolve();

  async function verify(checkpoint) {
    const stored = (await storage.get(checkpoint.target))[checkpoint.target];
    if (!stored || stored.id !== checkpoint.record || canonical(stored.values) !== checkpoint.expected) {
      return {state: "RECONCILE_REQUIRED", command: checkpoint.command};
    }
    return {state: "VERIFIED", command: checkpoint.command, record: stored.id};
  }

  async function run(message, sender) {
    const origin = senderOrigin(sender);
    if (!message || message.version !== version) throw new Error("Unsupported connector protocol.");
    if (message.type === "HELLO" && exact(message, ["version", "type"])) {
      return {version, state: "AVAILABLE", simulation: true};
    }
    if (!resourceId.test(message.project) || !tenantId.test(message.tenant)) throw new Error("Invalid project binding.");
    const binding = "pair:" + message.project;
    const expectedBinding = {origin, tenant: message.tenant};
    if (message.type === "PAIR" && exact(message, ["version", "type", "project", "tenant", "challenge"]) &&
        typeof message.challenge === "string" && secretPattern.test(message.challenge)) {
      const previous = (await storage.get(binding))[binding];
      if (previous && canonical(previous) !== canonical(expectedBinding)) throw new Error("Project belongs to a different origin.");
      await storage.set({[binding]: expectedBinding});
      return {...message, state: "PAIRED"};
    }
    const paired = (await storage.get(binding))[binding];
    if (!paired || canonical(paired) !== canonical(expectedBinding)) throw new Error("Pair this project first.");
    if (message.type === "DISCOVER" && exact(message, ["version", "type", "project", "tenant"])) {
      return {version, state: "PAIRED", tenant: paired.tenant, simulation: true,
        capabilities: Object.entries(adapters).map(([module, adapter]) => ({module, scope: adapter.scope,
          live: adapter.live, observedTypes: adapter.observedTypes}))};
    }
    const recovery = ["version", "type", "project", "tenant", "command"];
    if (!resourceId.test(message.command)) throw new Error("Invalid command identity.");
    const checkpointKey = "operation:" + message.project + ":" + message.command;
    const checkpoint = (await storage.get(checkpointKey))[checkpointKey];
    if (message.type === "VERIFY" && exact(message, recovery)) {
      return checkpoint ? verify(checkpoint) : {state: "NO_CHECKPOINT", command: message.command};
    }
    if (message.type !== "APPLY" || !exact(message, [...recovery, "secret"]) ||
        typeof message.secret !== "string" || !secretPattern.test(message.secret)) throw new Error("Unsupported command.");
    if (checkpoint) return verify(checkpoint);

    const response = await transport(origin + "/api/connector/claim", {
      method: "POST", redirect: "error", credentials: "omit", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({command: message.command, secret: message.secret}),
    });
    if (!response.ok) throw new Error("Workbench rejected the connector authorization.");
    const packet = await response.json();
    if (!exact(packet, ["version", "command", "project", "tenant", "plan", "fingerprint", "resource", "values", "expires"]) ||
        packet.version !== version || packet.command !== message.command || packet.project !== message.project ||
        packet.tenant !== message.tenant || !resourceId.test(packet.plan) || !fingerprint.test(packet.fingerprint) ||
        !Number.isInteger(packet.expires) || packet.expires * 1000 <= now() ||
        !exact(packet.resource, ["module", "key"]) || !Object.hasOwn(adapters, packet.resource.module)) {
      throw new Error("Invalid, expired or mismatched operation authorization.");
    }
    const {module, key} = packet.resource;
    adapters[module].validate(key, packet.values);
    const target = "target:" + message.project + ":" + module + ":" + key;
    const existing = (await storage.get(target))[target];
    if (existing) return {state: "DUPLICATE", command: message.command, record: existing.id};
    const intent = {command: packet.command, expected: canonical(packet.values), target, record: "ext-" + packet.command};
    await storage.set({[checkpointKey]: intent});
    await storage.set({[target]: {id: intent.record, values: packet.values}});
    return verify(intent);
  }

  return (message, sender) => {
    const result = pending.then(() => run(message, sender));
    pending = result.catch(() => {});
    return result;
  };
}
