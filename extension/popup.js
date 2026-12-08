const identifier = document.getElementById("identifier");
identifier.textContent = chrome.runtime.id;
document.getElementById("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(identifier.textContent);
    document.getElementById("copy").textContent = "Copied";
  } catch {
    document.getElementById("copy").textContent = "Select the ID to copy";
  }
});
