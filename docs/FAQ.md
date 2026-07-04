# Frequently Asked Questions (FAQ) — Claude Desktop RTL

Here are answers to the most common questions regarding the Claude Desktop RTL patch utility.

---

### Q1: Does this tool collect or transmit any of my data?
**A:** **No.** The patcher runs entirely locally on your system. It does not contain any analytics, telemetry, or network-bound libraries. The injected bidi script runs locally in your Electron process and only processes text rendering inside the viewport.

---

### Q2: Can this lead to my Anthropic account being banned or suspended?
**A:** **No.** This utility only modifies local CSS stylesheets and visual layout attributes (`dir="rtl"`, `text-align: right`) inside your local desktop interface. It does not alter your network payloads, API calls, prompt content, or interact with Anthropic's backend validation systems in any way.

---

### Q3: Does this work with the web browser version of Claude (claude.ai)?
**A:** **No.** This utility is specifically designed for the desktop client (Claude Desktop). If you need RTL support in Firefox or Chrome/Edge, search the Chrome Web Store or Firefox Add-ons for community-driven RTL extensions like **RTLify for Claude** or **Claude RTL Fix**.

---

### Q4: How does the tool determine if a paragraph is RTL or LTR?
**A:** The injected script scans the text of each element when it renders. It looks for the first "strong" directionality character. If the first strong character belongs to Arabic, Hebrew, or Persian Unicode blocks, the element resolves to RTL. Otherwise, it remains LTR. This ensures mixed-language sentences format and read correctly.

---

### Q5: Will this break my programming code blocks or formatting?
**A:** **No.** The script includes an explicit safety block that checks if an element (or any of its parents) is a code-related element (e.g. `pre`, `code`, `kbd`, Monaco editor, or CodeMirror editor). Code blocks are forced to remain strictly Left-to-Right (LTR) to ensure indentation, operators, and syntax highlight correctly.

---

### Q6: Can I customize the RTL CSS properties?
**A:** Yes. If you want to modify how the RTL paragraphs look (e.g., adjust margins, line-heights, or fonts), edit the `RTL_JS_PAYLOAD` string in [injector.py](file:///home/juya/Hub/toolbox/apps/claude-rtl/src/claude_rtl/injector.py) and run the install command again to apply your updates:
```bash
sudo python3 bin/claude-rtl install
```
