import {createConnector} from "./protocol.js";

const route = createConnector(chrome.storage.local);
chrome.runtime.onMessageExternal.addListener((message, sender, reply) => {
  route(message, sender).then(
    result => reply({ok: true, result}),
    error => reply({ok: false, error: error.message}),
  );
  return true;
});
