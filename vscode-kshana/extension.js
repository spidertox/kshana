// KSHANA VS Code extension: LSP client for `kshana lsp` (stdio JSON-RPC).
// No external dependencies: the protocol framing is implemented here so
// the .vsix needs no npm install. Provides diagnostics, hover,
// completion, document symbols and formatting from the real compiler.
"use strict";
const vscode = require("vscode");
const cp = require("child_process");

let client = null;
let diagnostics = null;
let output = null;

class LspClient {
  constructor(command, args) {
    this.proc = cp.spawn(command, args, { stdio: ["pipe", "pipe", "pipe"] });
    this.buffer = Buffer.alloc(0);
    this.nextId = 1;
    this.pending = new Map();
    this.proc.stdout.on("data", (chunk) => this.onData(chunk));
    this.proc.stderr.on("data", (chunk) => {
      if (output) output.append(chunk.toString());
    });
    this.proc.on("exit", (code) => {
      if (output) output.appendLine(`kshana lsp exited (${code})`);
      for (const { reject } of this.pending.values()) {
        reject(new Error("kshana lsp exited"));
      }
      this.pending.clear();
      if (client === this) client = null;
    });
    this.proc.on("error", (err) => {
      vscode.window.showErrorMessage(
        `KSHANA: cannot start language server (${command}): ${err.message}. ` +
        "Set kshana.serverPath to your kshana binary.");
    });
  }

  onData(chunk) {
    this.buffer = Buffer.concat([this.buffer, chunk]);
    for (;;) {
      const headerEnd = this.buffer.indexOf("\r\n\r\n");
      if (headerEnd < 0) return;
      const header = this.buffer.slice(0, headerEnd).toString("ascii");
      const match = /Content-Length:\s*(\d+)/i.exec(header);
      if (!match) { this.buffer = this.buffer.slice(headerEnd + 4); continue; }
      const length = parseInt(match[1], 10);
      const start = headerEnd + 4;
      if (this.buffer.length < start + length) return;
      const body = this.buffer.slice(start, start + length).toString("utf8");
      this.buffer = this.buffer.slice(start + length);
      let msg;
      try { msg = JSON.parse(body); } catch { continue; }
      if (msg.id !== undefined && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || "LSP error"));
        else resolve(msg.result);
      } else if (msg.method === "textDocument/publishDiagnostics") {
        applyDiagnostics(msg.params);
      }
    }
  }

  send(obj) {
    const body = Buffer.from(JSON.stringify(obj), "utf8");
    this.proc.stdin.write(`Content-Length: ${body.length}\r\n\r\n`);
    this.proc.stdin.write(body);
  }

  request(method, params) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.send({ jsonrpc: "2.0", id, method, params });
    });
  }

  notify(method, params) {
    this.send({ jsonrpc: "2.0", method, params });
  }

  async stop() {
    try { await this.request("shutdown", null); } catch { /* already gone */ }
    this.notify("exit", null);
    this.proc.kill();
  }
}

function applyDiagnostics(params) {
  if (!diagnostics || !params) return;
  const uri = vscode.Uri.parse(params.uri);
  const items = (params.diagnostics || []).map((d) => {
    const range = new vscode.Range(
      d.range.start.line, d.range.start.character,
      d.range.end.line, d.range.end.character);
    const severity = d.severity === 2
      ? vscode.DiagnosticSeverity.Warning
      : vscode.DiagnosticSeverity.Error;
    const diag = new vscode.Diagnostic(range, d.message, severity);
    diag.source = d.source || "kshana";
    if (d.code) diag.code = d.code;
    return diag;
  });
  diagnostics.set(uri, items);
}

function isKshana(doc) {
  return doc && doc.languageId === "kshana";
}

async function startServer() {
  const config = vscode.workspace.getConfiguration("kshana");
  const command = config.get("serverPath") || "kshana";
  const args = config.get("serverArgs") || ["lsp"];
  client = new LspClient(command, args);
  await client.request("initialize", {
    processId: process.pid,
    rootUri: vscode.workspace.workspaceFolders?.[0]?.uri.toString() ?? null,
    capabilities: {},
  });
  client.notify("initialized", {});
  for (const doc of vscode.workspace.textDocuments) {
    if (isKshana(doc)) sendOpen(doc);
  }
  if (output) output.appendLine(`kshana lsp started: ${command} ${args.join(" ")}`);
}

function sendOpen(doc) {
  client.notify("textDocument/didOpen", {
    textDocument: {
      uri: doc.uri.toString(), languageId: "kshana",
      version: doc.version, text: doc.getText(),
    },
  });
}

function ensureClient() {
  if (!client) throw new Error("KSHANA language server is not running");
  return client;
}

const COMPLETION_KINDS = {
  2: vscode.CompletionItemKind.Method, 3: vscode.CompletionItemKind.Function,
  6: vscode.CompletionItemKind.Variable, 8: vscode.CompletionItemKind.Interface,
  14: vscode.CompletionItemKind.Keyword, 15: vscode.CompletionItemKind.Snippet,
  22: vscode.CompletionItemKind.Struct,
  25: vscode.CompletionItemKind.TypeParameter,
};
const SYMBOL_KINDS = {
  5: vscode.SymbolKind.Class, 6: vscode.SymbolKind.Method,
  11: vscode.SymbolKind.Interface, 12: vscode.SymbolKind.Function,
  13: vscode.SymbolKind.Variable, 23: vscode.SymbolKind.Struct,
};

async function activate(context) {
  output = vscode.window.createOutputChannel("KSHANA LSP");
  diagnostics = vscode.languages.createDiagnosticCollection("kshana");
  context.subscriptions.push(output, diagnostics);

  context.subscriptions.push(
    vscode.commands.registerCommand("kshana.restartServer", async () => {
      if (client) await client.stop();
      await startServer();
    }));

  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument((doc) => {
      if (client && isKshana(doc)) sendOpen(doc);
    }),
    vscode.workspace.onDidChangeTextDocument((event) => {
      if (!client || !isKshana(event.document)) return;
      client.notify("textDocument/didChange", {
        textDocument: {
          uri: event.document.uri.toString(),
          version: event.document.version,
        },
        // incremental sync (server textDocumentSync: 2); fall back to
        // full text if VS Code gives no ranges
        contentChanges: event.contentChanges.length
          ? event.contentChanges.map((c) => ({
              range: {
                start: { line: c.range.start.line,
                         character: c.range.start.character },
                end: { line: c.range.end.line,
                       character: c.range.end.character },
              },
              text: c.text,
            }))
          : [{ text: event.document.getText() }],
      });
    }),
    vscode.workspace.onDidSaveTextDocument((doc) => {
      if (!client || !isKshana(doc)) return;
      client.notify("textDocument/didSave", {
        textDocument: { uri: doc.uri.toString() },
        text: doc.getText(),
      });
    }),
    vscode.workspace.onDidCloseTextDocument((doc) => {
      if (!client || !isKshana(doc)) return;
      client.notify("textDocument/didClose", {
        textDocument: { uri: doc.uri.toString() },
      });
      diagnostics.delete(doc.uri);
    }));

  const selector = { language: "kshana", scheme: "file" };
  const untitled = { language: "kshana", scheme: "untitled" };

  context.subscriptions.push(
    vscode.languages.registerHoverProvider([selector, untitled], {
      async provideHover(doc, position) {
        const result = await ensureClient().request("textDocument/hover", {
          textDocument: { uri: doc.uri.toString() },
          position: { line: position.line, character: position.character },
        });
        if (!result || !result.contents) return null;
        const md = new vscode.MarkdownString(result.contents.value);
        return new vscode.Hover(md);
      },
    }),
    vscode.languages.registerCompletionItemProvider([selector, untitled], {
      async provideCompletionItems(doc, position) {
        const result = await ensureClient().request(
          "textDocument/completion", {
            textDocument: { uri: doc.uri.toString() },
            position: { line: position.line, character: position.character },
          });
        return (result || []).map((item) => {
          const completion = new vscode.CompletionItem(
            item.label, COMPLETION_KINDS[item.kind] ||
            vscode.CompletionItemKind.Text);
          completion.detail = item.detail;
          if (item.documentation) {
            completion.documentation = new vscode.MarkdownString(
              item.documentation.value || item.documentation);
          }
          if (item.insertText) {
            completion.insertText = item.insertTextFormat === 2
              ? new vscode.SnippetString(item.insertText)
              : item.insertText;
          }
          return completion;
        });
      },
    }, ".", "$", "%", "&"),
    vscode.languages.registerDocumentSymbolProvider([selector, untitled], {
      async provideDocumentSymbols(doc) {
        const result = await ensureClient().request(
          "textDocument/documentSymbol", {
            textDocument: { uri: doc.uri.toString() },
          });
        return (result || []).map((sym) => new vscode.DocumentSymbol(
          sym.name, sym.detail || "",
          SYMBOL_KINDS[sym.kind] || vscode.SymbolKind.Variable,
          new vscode.Range(sym.range.start.line, sym.range.start.character,
                           sym.range.end.line, sym.range.end.character),
          new vscode.Range(sym.selectionRange.start.line,
                           sym.selectionRange.start.character,
                           sym.selectionRange.end.line,
                           sym.selectionRange.end.character)));
      },
    }),
    vscode.languages.registerDefinitionProvider([selector, untitled], {
      async provideDefinition(doc, position) {
        const result = await ensureClient().request(
          "textDocument/definition", {
            textDocument: { uri: doc.uri.toString() },
            position: { line: position.line, character: position.character },
          });
        if (!result || !result.range) return null;
        return new vscode.Location(
          vscode.Uri.parse(result.uri),
          new vscode.Range(result.range.start.line,
                           result.range.start.character,
                           result.range.end.line,
                           result.range.end.character));
      },
    }),
    vscode.languages.registerReferenceProvider([selector, untitled], {
      async provideReferences(doc, position) {
        const result = await ensureClient().request(
          "textDocument/references", {
            textDocument: { uri: doc.uri.toString() },
            position: { line: position.line, character: position.character },
            context: { includeDeclaration: true },
          });
        return (result || []).map((loc) => new vscode.Location(
          vscode.Uri.parse(loc.uri),
          new vscode.Range(loc.range.start.line, loc.range.start.character,
                           loc.range.end.line, loc.range.end.character)));
      },
    }),
    vscode.languages.registerRenameProvider([selector, untitled], {
      async prepareRename(doc, position) {
        const result = await ensureClient().request(
          "textDocument/prepareRename", {
            textDocument: { uri: doc.uri.toString() },
            position: { line: position.line, character: position.character },
          });
        if (!result) throw new Error("Cannot rename this symbol");
        return new vscode.Range(result.start.line, result.start.character,
                                result.end.line, result.end.character);
      },
      async provideRenameEdits(doc, position, newName) {
        const result = await ensureClient().request(
          "textDocument/rename", {
            textDocument: { uri: doc.uri.toString() },
            position: { line: position.line, character: position.character },
            newName,
          });
        const edit = new vscode.WorkspaceEdit();
        if (!result || !result.changes) return edit;
        for (const [uri, edits] of Object.entries(result.changes)) {
          for (const e of edits) {
            edit.replace(vscode.Uri.parse(uri),
              new vscode.Range(e.range.start.line, e.range.start.character,
                               e.range.end.line, e.range.end.character),
              e.newText);
          }
        }
        return edit;
      },
    }),
    vscode.languages.registerDocumentFormattingEditProvider(
      [selector, untitled], {
        async provideDocumentFormattingEdits(doc) {
          const result = await ensureClient().request(
            "textDocument/formatting", {
              textDocument: { uri: doc.uri.toString() },
              options: { tabSize: 4, insertSpaces: true },
            });
          return (result || []).map((edit) => vscode.TextEdit.replace(
            new vscode.Range(edit.range.start.line, edit.range.start.character,
                             edit.range.end.line, edit.range.end.character),
            edit.newText));
        },
      }));

  await startServer();
}

async function deactivate() {
  if (client) await client.stop();
  client = null;
}

module.exports = { activate, deactivate };
