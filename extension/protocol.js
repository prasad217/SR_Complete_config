import {adapters} from "./adapters.js";

export const version = 1;
const resourceId = /^[a-f0-9]{32}$/;
const tenantId = /^synthetic-[a-f0-9]{24}$/;
const fingerprint = /^[a-f0-9]{64}$/;
const secretPattern = /^[A-Za-z0-9_-]{43}$/;

function matches(pattern, value) {
  return typeof value === "string" && pattern.test(value);
}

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

  async function verify(checkpoint, command) {
    const reconcile = {state: "RECONCILE_REQUIRED", command};
    if (checkpoint.command !== command || checkpoint.conflict) return reconcile;
    const stored = (await storage.get(checkpoint.target))[checkpoint.target];
    if (!stored || stored.id !== checkpoint.record || canonical(stored.values) !== checkpoint.expected) {
      return reconcile;
    }
    const effect = checkpoint.effect || (stored.id === "ext-" + command ? "created" : "existing_identical");
    const state = effect === "existing_identical" ? "DUPLICATE" : "VERIFIED";
    const receipt = {state, command, record: stored.id};
    if (checkpoint.batch) Object.assign(receipt, {effect, values: stored.values});
    return receipt;
  }

  async function run(message, sender) {
    const origin = senderOrigin(sender);
    if (!message || message.version !== version) throw new Error("Unsupported connector protocol.");
    if (message.type === "HELLO" && exact(message, ["version", "type"])) {
      return {version, state: "AVAILABLE", simulation: true, batch: true};
    }
    if (!matches(resourceId, message.project) || !matches(tenantId, message.tenant)) throw new Error("Invalid project binding.");
    const binding = "pair:" + message.project;
    const expectedBinding = {origin, tenant: message.tenant};
    if (message.type === "PAIR" && exact(message, ["version", "type", "project", "tenant", "challenge"]) &&
        matches(secretPattern, message.challenge)) {
      const previous = (await storage.get(binding))[binding];
      if (previous && canonical(previous) !== canonical(expectedBinding)) throw new Error("Project belongs to a different origin.");
      if (!previous) await storage.set({[binding]: expectedBinding});
      return {...message, state: "PAIRED"};
    }
    const paired = (await storage.get(binding))[binding];
    if (!paired || canonical(paired) !== canonical(expectedBinding)) throw new Error("Pair this project first.");
    if (message.type === "DISCOVER" && exact(message, ["version", "type", "project", "tenant"])) {
      return {version, state: "PAIRED", tenant: paired.tenant, simulation: true, batch: true,
        capabilities: Object.entries(adapters).map(([module, adapter]) => ({module, scope: adapter.scope,
          live: adapter.live, observedTypes: adapter.observedTypes}))};
    }
    const recovery = ["version", "type", "project", "tenant", "command"];
    if (!matches(resourceId, message.command)) throw new Error("Invalid command identity.");
    const checkpointKey = "operation:" + message.project + ":" + message.command;
    const checkpoint = (await storage.get(checkpointKey))[checkpointKey];
    if (message.type === "VERIFY" && exact(message, recovery)) {
      return checkpoint ? verify(checkpoint, message.command) : {state: "NO_CHECKPOINT", command: message.command};
    }
    if (message.type !== "APPLY" || !exact(message, [...recovery, "secret"]) ||
        !matches(secretPattern, message.secret)) throw new Error("Unsupported command.");
    if (checkpoint) return verify(checkpoint, message.command);

    const response = await transport(origin + "/api/connector/claim", {
      method: "POST", redirect: "error", credentials: "omit", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({command: message.command, secret: message.secret}),
    });
    if (!response.ok) throw new Error("Workbench rejected the connector authorization.");
    const packet = await response.json();
    const packetKeys = ["version", "command", "project", "tenant", "plan", "fingerprint", "resource", "values", "expires"];
    const batch = packet && Object.hasOwn(packet, "before");
    if (!exact(packet, batch ? [...packetKeys, "before"] : packetKeys) ||
        packet.version !== version || packet.command !== message.command || packet.project !== message.project ||
        packet.tenant !== message.tenant || !matches(resourceId, packet.plan) || !matches(fingerprint, packet.fingerprint) ||
        !Number.isInteger(packet.expires) || packet.expires * 1000 <= now() ||
        !exact(packet.resource, ["module", "key"]) || !Object.hasOwn(adapters, packet.resource.module)) {
      throw new Error("Invalid, expired or mismatched operation authorization.");
    }
    const before = packet.before ?? null;
    if (before !== null && (!exact(before, ["record_id", "values"]) ||
        typeof before.record_id !== "string" || !before.record_id || before.record_id.length > 160 ||
        !before.values || typeof before.values !== "object" || Array.isArray(before.values))) {
      throw new Error("Invalid connector update precondition.");
    }
    const {module, key} = packet.resource;
    adapters[module].validate(key, packet.values);
    const target = "target:" + message.project + ":" + module + ":" + key;
    const expected = canonical(packet.values);
    const existing = (await storage.get(target))[target];
    const matchesBefore = before && existing?.id === before.record_id &&
      canonical(existing.values) === canonical(before.values);
    const identical = typeof existing?.id === "string" && existing.id &&
      (!before || before.record_id === existing.id) && canonical(existing.values) === expected;
    if (identical) {
      const intent = {command: packet.command, expected, target, record: existing.id,
        batch, effect: "existing_identical"};
      await storage.set({[checkpointKey]: intent});
      return verify(intent, message.command);
    }
    if ((before && !matchesBefore) || (!before && existing)) {
      const conflict = {command: packet.command, target, conflict: true};
      await storage.set({[checkpointKey]: conflict});
      return verify(conflict, message.command);
    }
    const intent = {command: packet.command, expected, target, record: before?.record_id ?? "ext-" + packet.command,
      batch, effect: before ? "updated" : "created"};
    await storage.set({[checkpointKey]: intent});
    await storage.set({[target]: {id: intent.record, values: packet.values}});
    return verify(intent, message.command);
  }

  return (message, sender) => {
    const result = pending.then(() => run(message, sender));
    pending = result.catch(() => {});
    return result;
  };
}
