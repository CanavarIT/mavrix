// Starts `mavrix lsp` and connects VS Code to it (errors, formatting, completion, hover, outline).
const { workspace } = require("vscode");
const { LanguageClient } = require("vscode-languageclient/node");

let client;

function activate() {
  const command = workspace.getConfiguration("mavrix").get("path") || "mavrix";
  client = new LanguageClient(
    "mavrix",
    "Mavrix",
    { command, args: ["lsp"] },
    { documentSelector: [{ scheme: "file", language: "mavrix" }, { scheme: "untitled", language: "mavrix" }] }
  );
  client.start();
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
