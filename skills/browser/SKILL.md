---
name: browser
description: Inspect web pages in a headless Chrome browser. Navigate to URLs, take screenshots, capture JS errors, evaluate JavaScript, inspect DOM. Use when debugging web UIs, checking for JS errors, or visually inspecting a running web app. Zero dependencies — uses the host Chrome installation via CDP.
---

# Browser Inspection

Headless Chrome browser control via Chrome DevTools Protocol (CDP). Launches a headless Chrome instance, connects over CDP using only Node builtins (no npm dependencies).

In every command below, `browser` stands for `node <skill-dir>/browser.mjs`, where `<skill-dir>` is the absolute path of the folder that holds this file. There is no `browser` executable. To use the short form, define it in the same shell call:

```bash
browser() { node <skill-dir>/browser.mjs "$@"; }
```

## Quick Start

```bash
# Start headless Chrome (do this once per session)
browser start

# Navigate + screenshot
browser navigate http://127.0.0.1:61700/?session=abc123
browser screenshot              # → /tmp/browser-screenshot.png

# Debug JS errors
browser errors

# Evaluate JS in page context
browser eval "document.querySelectorAll('.agent-row').length"

# Get DOM
browser html ".activity-feed"

# Stop when done
browser stop
```

## Commands

| Command             | Description                                                  |
| ------------------- | ------------------------------------------------------------ |
| `start`             | Launch headless Chrome on port 9222 (idempotent)             |
| `stop`              | Kill the headless Chrome instance                            |
| `tabs`              | List open tabs/targets                                       |
| `navigate <url>`    | Navigate the active tab to a URL                             |
| `screenshot [file]` | Save PNG screenshot (default: `/tmp/browser-screenshot.png`) |
| `errors`            | Show JavaScript exceptions and error-level log entries       |
| `console`           | Show captured console messages (log/warn/error)              |
| `eval <js>`         | Evaluate JavaScript expression in the page context           |
| `html [selector]`   | Get outerHTML of an element (default: `body`)                |
| `network [seconds]` | Capture network requests for N seconds (default: 2)          |
| `wait [ms]`         | Wait N milliseconds then take a screenshot                   |

## Environment Variables

| Variable      | Default       | Description           |
| ------------- | ------------- | --------------------- |
| `CDP_PORT`    | `9222`        | Chrome debugging port |
| `CHROME_PATH` | Auto-detected | Path to Chrome binary |

## Typical Workflow

1. User gives you a URL like `http://127.0.0.1:61700/?session=...`
2. Start Chrome: `browser start`
3. Navigate: `browser navigate <url>`
4. Screenshot to see the page: `browser screenshot` then read the PNG
5. Check for errors: `browser errors`
6. Inspect specific elements: `browser html ".some-selector"`
7. Evaluate JS for debugging: `browser eval "someExpression"`
8. When done: `browser stop`

## Notes

- Chrome is launched headless with `--headless=new` — no visible window, no disruption to the user's browser
- The Chrome process is tracked via a PID file at `/tmp/chrome-headless-koan.pid`
- `start` is idempotent — if Chrome is already running on the port, it's a no-op
- Screenshots are the primary way to "see" the page — use the `read` tool on the PNG file
- Console/error capture only catches messages from the moment of connection — for startup errors, navigate then immediately check `errors`
