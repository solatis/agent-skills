#!/usr/bin/env node
// Headless Chrome browser control via CDP.
// Zero dependencies — uses Node builtins + undici WebSocket.

import { promises as fs } from "node:fs";
import { execSync, spawn } from "node:child_process";
import http from "node:http";
import crypto from "node:crypto";

// ---- Minimal WebSocket client (Node built-ins only) ----
// Handles text frames up to 2^32 bytes. No extensions, no binary, no ping/pong.
// Sufficient for CDP which sends JSON messages.

class MiniWS {
  constructor(url) {
    this.url = new URL(url);
    this.socket = null;
    this._onmessage = null;
    this._onopen = null;
    this._onerror = null;
    this._buf = Buffer.alloc(0);
  }

  connect() {
    return new Promise((resolve, reject) => {
      const key = crypto.randomBytes(16).toString("base64");
      const req = http.request({
        hostname: this.url.hostname,
        port: this.url.port || 80,
        path: this.url.pathname + this.url.search,
        method: "GET",
        headers: {
          "Upgrade": "websocket",
          "Connection": "Upgrade",
          "Sec-WebSocket-Key": key,
          "Sec-WebSocket-Version": "13",
        },
      });

      req.on("upgrade", (res, socket) => {
        this.socket = socket;
        socket.on("data", (chunk) => this._onData(chunk));
        socket.on("error", (e) => { if (this._onerror) this._onerror(e); });
        socket.on("close", () => {});
        if (this._onopen) this._onopen();
        resolve();
      });

      req.on("error", reject);
      req.end();
    });
  }

  _onData(chunk) {
    this._buf = Buffer.concat([this._buf, chunk]);
    while (this._buf.length >= 2) {
      const opcode = this._buf[0] & 0x0f;
      const b1 = this._buf[1] & 0x7f;
      let payloadLen, headerLen;
      if (b1 <= 125) { payloadLen = b1; headerLen = 2; }
      else if (b1 === 126) {
        if (this._buf.length < 4) return;
        payloadLen = this._buf.readUInt16BE(2); headerLen = 4;
      } else {
        if (this._buf.length < 10) return;
        payloadLen = this._buf.readUInt32BE(2) * 0x100000000 + this._buf.readUInt32BE(6);
        headerLen = 10;
      }
      const totalLen = headerLen + payloadLen;
      if (this._buf.length < totalLen) return;

      const payload = this._buf.subarray(headerLen, totalLen);
      this._buf = this._buf.subarray(totalLen);

      // opcode 1 = text, 8 = close, 9 = ping, 10 = pong
      if (opcode === 1 && this._onmessage) {
        this._onmessage(payload.toString("utf8"));
      } else if (opcode === 8) {
        this.close();
        return;
      }
    }
  }

  send(data) {
    const payload = Buffer.from(data, "utf8");
    const mask = crypto.randomBytes(4);
    let header;
    if (payload.length <= 125) {
      header = Buffer.alloc(6);
      header[0] = 0x81; // FIN + text
      header[1] = 0x80 | payload.length; // MASK + length
      mask.copy(header, 2);
    } else if (payload.length <= 65535) {
      header = Buffer.alloc(8);
      header[0] = 0x81;
      header[1] = 0x80 | 126;
      header.writeUInt16BE(payload.length, 2);
      mask.copy(header, 4);
    } else {
      header = Buffer.alloc(14);
      header[0] = 0x81;
      header[1] = 0x80 | 127;
      header.writeUInt32BE(0, 2);
      header.writeUInt32BE(payload.length, 6);
      mask.copy(header, 10);
    }
    // Apply mask to payload
    const masked = Buffer.alloc(payload.length);
    for (let i = 0; i < payload.length; i++) {
      masked[i] = payload[i] ^ mask[i & 3];
    }
    this.socket.write(Buffer.concat([header, masked]));
  }

  close() {
    if (this.socket) {
      // Send close frame
      const mask = crypto.randomBytes(4);
      const frame = Buffer.alloc(6);
      frame[0] = 0x88; frame[1] = 0x80;
      mask.copy(frame, 2);
      try { this.socket.write(frame); } catch {}
      this.socket.end();
    }
  }
}

const CDP_PORT = process.env.CDP_PORT || "9222";
const CDP_HTTP = `http://127.0.0.1:${CDP_PORT}`;
const PID_FILE = "/tmp/chrome-headless-koan.pid";

function detectChrome() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const candidates = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium-browser",
    "/usr/bin/chromium",
  ];
  for (const c of candidates) {
    try { execSync(`test -x "${c}"`, { stdio: "ignore" }); return c; } catch {}
  }
  throw new Error("Chrome not found. Set CHROME_PATH environment variable.");
}

// ---- Chrome lifecycle ----

async function isRunning() {
  try {
    const res = await fetch(`${CDP_HTTP}/json/version`);
    return res.ok;
  } catch { return false; }
}

async function cmdStart() {
  if (await isRunning()) {
    console.log(`Chrome already running on port ${CDP_PORT}`);
    return;
  }

  const chrome = detectChrome();
  const child = spawn(chrome, [
    "--headless=new",
    `--remote-debugging-port=${CDP_PORT}`,
    "--no-first-run",
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-default-apps",
    "--disable-extensions",
    "--disable-sync",
    "--disable-translate",
    "--mute-audio",
    "--no-default-browser-check",
    `--user-data-dir=/tmp/chrome-headless-koan-profile`,
  ], {
    stdio: "ignore",
    detached: true,
  });
  child.unref();

  await fs.writeFile(PID_FILE, String(child.pid));

  // Wait for CDP to be ready.
  for (let i = 0; i < 30; i++) {
    await new Promise((r) => setTimeout(r, 200));
    if (await isRunning()) {
      console.log(`Chrome headless started (pid ${child.pid}, port ${CDP_PORT})`);
      return;
    }
  }
  throw new Error("Chrome failed to start within 6 seconds");
}

async function cmdStop() {
  try {
    const pid = (await fs.readFile(PID_FILE, "utf8")).trim();
    process.kill(Number(pid), "SIGTERM");
    await fs.unlink(PID_FILE).catch(() => {});
    console.log(`Chrome stopped (pid ${pid})`);
  } catch {
    // Fallback: kill by port.
    try {
      execSync(`lsof -ti :${CDP_PORT} | xargs kill 2>/dev/null`, { stdio: "ignore" });
      console.log("Chrome stopped (by port)");
    } catch {
      console.log("No Chrome process found");
    }
  }
}

// ---- CDP helpers ----

async function getTargets() {
  const res = await fetch(`${CDP_HTTP}/json`);
  if (!res.ok) throw new Error(`CDP HTTP ${res.status}`);
  return res.json();
}

async function getPageTarget() {
  const targets = await getTargets();
  const page = targets.find((t) => t.type === "page");
  if (!page) throw new Error("No page targets. Navigate to a URL first.");
  return page;
}

class CDP {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.id = 1;
    this.pending = new Map();
    this.consoleMessages = [];
    this.errors = [];
    this.logEntries = [];
    this.networkResponses = [];
  }

  async connect() {
    this.ws = new MiniWS(this.wsUrl);
    this.ws._onmessage = (data) => {
      const msg = JSON.parse(data);
      if (msg.id !== undefined) {
        const p = this.pending.get(msg.id);
        if (p) { this.pending.delete(msg.id); msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result); }
      } else if (msg.method) {
        this._handleEvent(msg);
      }
    };
    await this.ws.connect();
  }

  _handleEvent(msg) {
    if (msg.method === "Runtime.consoleAPICalled") {
      const args = (msg.params.args || []).map((a) => a.value ?? a.description ?? a.type).join(" ");
      this.consoleMessages.push({ type: msg.params.type, text: args });
    }
    if (msg.method === "Runtime.exceptionThrown") {
      const ex = msg.params.exceptionDetails;
      this.errors.push({
        text: ex.exception?.description || ex.text || "Unknown error",
        url: ex.url, line: ex.lineNumber, col: ex.columnNumber,
      });
    }
    if (msg.method === "Log.entryAdded") {
      this.logEntries.push(msg.params.entry);
    }
    if (msg.method === "Network.responseReceived") {
      const r = msg.params.response;
      this.networkResponses.push({ url: r.url, status: r.status, type: msg.params.type });
    }
  }

  send(method, params = {}) {
    const id = this.id++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() { if (this.ws) this.ws.close(); }
}

async function withCDP(fn) {
  const target = await getPageTarget();
  const cdp = new CDP(target.webSocketDebuggerUrl);
  await cdp.connect();
  try { return await fn(cdp); }
  finally { await cdp.close(); }
}

// ---- Commands ----

async function cmdTabs() {
  const targets = await getTargets();
  for (const t of targets) {
    const marker = t.type === "page" ? "→" : " ";
    console.log(`${marker} [${t.type}] ${t.title || "(untitled)"}`);
    console.log(`  ${t.url}`);
  }
}

async function cmdNavigate(url) {
  if (!url) { console.error("Usage: browser navigate <url>"); process.exit(1); }
  await withCDP(async (cdp) => {
    await cdp.send("Page.enable");
    await cdp.send("Page.navigate", { url });
    // Wait for load event or timeout.
    await new Promise((resolve) => {
      let done = false;
      const originalHandler = cdp._handleEvent.bind(cdp);
      cdp._handleEvent = (msg) => {
        originalHandler(msg);
        if (msg.method === "Page.loadEventFired" && !done) { done = true; resolve(); }
      };
      setTimeout(() => { if (!done) { done = true; resolve(); } }, 15000);
    });
    console.log(`Navigated to ${url}`);
  });
}

async function cmdScreenshot(file) {
  const out = file || "/tmp/browser-screenshot.png";
  await withCDP(async (cdp) => {
    const result = await cdp.send("Page.captureScreenshot", { format: "png" });
    const buf = Buffer.from(result.data, "base64");
    await fs.writeFile(out, buf);
    console.log(`Screenshot: ${out} (${buf.length} bytes)`);
  });
}

async function cmdErrors() {
  await withCDP(async (cdp) => {
    await cdp.send("Runtime.enable");
    await cdp.send("Log.enable");
    await new Promise((r) => setTimeout(r, 800));

    const errors = [
      ...cdp.errors.map((e) => ({ text: e.text, loc: e.url ? `${e.url}:${e.line}:${e.col}` : null })),
      ...cdp.logEntries.filter((e) => e.level === "error").map((e) => ({ text: e.text, loc: e.url ? `${e.url}:${e.lineNumber}` : null })),
    ];

    if (errors.length === 0) {
      console.log("No JavaScript errors detected.");
    } else {
      for (const err of errors) {
        console.log(`ERROR: ${err.text}`);
        if (err.loc) console.log(`  at ${err.loc}`);
      }
    }
  });
}

async function cmdConsole() {
  await withCDP(async (cdp) => {
    await cdp.send("Runtime.enable");
    await new Promise((r) => setTimeout(r, 500));
    if (cdp.consoleMessages.length === 0) {
      console.log("(no console messages captured)");
    } else {
      for (const m of cdp.consoleMessages) {
        console.log(`[${m.type}] ${m.text}`);
      }
    }
  });
}

async function cmdEval(expression) {
  if (!expression) { console.error("Usage: browser eval <js>"); process.exit(1); }
  await withCDP(async (cdp) => {
    const result = await cdp.send("Runtime.evaluate", {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (result.exceptionDetails) {
      console.error("Exception:", result.exceptionDetails.exception?.description || result.exceptionDetails.text);
    } else {
      const val = result.result;
      if (val.type === "undefined") console.log("undefined");
      else if (val.value !== undefined) console.log(typeof val.value === "string" ? val.value : JSON.stringify(val.value, null, 2));
      else console.log(val.description || val.type);
    }
  });
}

async function cmdHtml(selector) {
  const sel = selector || "body";
  const expr = `document.querySelector(${JSON.stringify(sel)})?.outerHTML || '(not found)'`;
  await cmdEval(expr);
}

async function cmdNetwork(seconds) {
  const duration = (parseInt(seconds) || 2) * 1000;
  await withCDP(async (cdp) => {
    await cdp.send("Network.enable");
    await new Promise((r) => setTimeout(r, duration));
    if (cdp.networkResponses.length === 0) {
      console.log(`(no network requests captured in ${duration / 1000}s)`);
    } else {
      for (const r of cdp.networkResponses) {
        console.log(`${r.status} ${r.type.padEnd(12)} ${r.url}`);
      }
    }
  });
}

async function cmdWait(ms) {
  const delay = parseInt(ms) || 2000;
  console.log(`Waiting ${delay}ms...`);
  await new Promise((r) => setTimeout(r, delay));
  await cmdScreenshot();
}

// ---- Main ----

const [, , cmd, ...args] = process.argv;

const commands = {
  start:      () => cmdStart(),
  stop:       () => cmdStop(),
  tabs:       () => cmdTabs(),
  navigate:   () => cmdNavigate(args[0]),
  screenshot: () => cmdScreenshot(args[0]),
  errors:     () => cmdErrors(),
  console:    () => cmdConsole(),
  eval:       () => cmdEval(args.join(" ")),
  html:       () => cmdHtml(args[0]),
  network:    () => cmdNetwork(args[0]),
  wait:       () => cmdWait(args[0]),
};

if (!cmd || !commands[cmd]) {
  console.log(`Usage: browser <command> [args]

Lifecycle:
  start                   Launch headless Chrome (idempotent)
  stop                    Kill headless Chrome

Inspection:
  tabs                    List open tabs
  navigate <url>          Navigate to URL
  screenshot [file]       Save screenshot (default: /tmp/browser-screenshot.png)
  errors                  Show JavaScript errors
  console                 Show console messages
  eval <js>               Evaluate JS in page context
  html [selector]         Get outerHTML (default: body)
  network [seconds]       Capture network traffic
  wait [ms]               Wait then screenshot`);
  process.exit(1);
}

try {
  await commands[cmd]();
} catch (err) {
  if (err.cause?.code === "ECONNREFUSED" || err.message?.includes("fetch failed")) {
    console.error(`Cannot connect to Chrome on port ${CDP_PORT}`);
    console.error(`Run: browser start`);
    process.exit(1);
  }
  console.error(`Error: ${err.message}`);
  process.exit(1);
}
