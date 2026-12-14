// Only virtual files are accessible. A directory is a Map, a file is a string.
const BIO = "Came here for the joy of programming. Joy and programming both left the chat.";

const root = new Map([
  [
    "README.md",
    "Explore projects/ with cd and ls. Try cat zen.py and python zen.py.",
  ],
  ["bio.txt", BIO],
  ["zen.py", "import this"],
  [
    "landscape.md",
    "The sunset uses sample data. Each point on the ridge represents one week. Higher peaks mean more contributions. Hover, tap or use the arrow keys to inspect a week.",
  ],
]);
const projects = new Map();
root.set("projects", projects);
for (const article of document.querySelectorAll("#projects article")) {
  const text = article.querySelector("p").textContent;
  projects.set(article.id, new Map([["README.md", text]]));
}

const MODIFIED = {
  projects: "14 Dec 14:04",
  "dicey-home": "01 Dec 17:23",
  "dicey-bar": "30 Nov 01:51",
  "dicey-skills": "17 Nov 06:32",
  "README.md": "14 Dec 14:04",
  "bio.txt": "13 Dec 19:29",
  "zen.py": "13 Dec 18:10",
  "landscape.md": "14 Dec 12:20",
};

const zen = `The Zen of Python, by Tim Peters

Beautiful is better than ugly.
Explicit is better than implicit.
Simple is better than complex.
Complex is better than complicated.
Flat is better than nested.
Sparse is better than dense.
Readability counts.
Special cases aren't special enough to break the rules.
Although practicality beats purity.
Errors should never pass silently.
Unless explicitly silenced.
In the face of ambiguity, refuse the temptation to guess.
There should be one-- and preferably only one --obvious way to do it.
Although that way may not be obvious at first unless you're Dutch.
Now is better than never.
Although never is often better than *right* now.
If the implementation is hard to explain, it's a bad idea.
If the implementation is easy to explain, it may be a good idea.
Namespaces are one honking great idea -- let's do more of those!`;

const SVG_NS = "http://www.w3.org/2000/svg";

const terminal = document.querySelector(".terminal");
const input = terminal.querySelector("input");
const output = document.querySelector("#output");
const historyLines = [];
let historyIndex = 0;
let cwd = [];

// Paths are relative to this simulated home directory, even when written as ~/...
function lookup(path) {
  if (path.startsWith("/") || (path.startsWith("~") && path !== "~" && !path.startsWith("~/"))) return;
  const parts = path.startsWith("~") ? [] : [...cwd];
  const stack = [root];
  for (const name of parts) stack.push(stack.at(-1).get(name));
  for (const name of path.replace(/^~/, "").split("/")) {
    const dir = stack.at(-1);
    if (!(dir instanceof Map)) return;
    if (!name || name === ".") continue;
    if (name === "..") {
      if (!parts.length) return;
      parts.pop();
      stack.pop();
    } else {
      if (!dir.has(name)) return;
      parts.push(name);
      stack.push(dir.get(name));
    }
  }
  return { parts, value: stack.at(-1) };
}

function button(label, command) {
  const el = document.createElement("button");
  el.textContent = label;
  el.onclick = () => {
    run(command);
    if (matchMedia("(max-width: 640px)").matches) terminal.scrollIntoView({ block: "nearest" });
    else input.focus({ preventScroll: true });
  };
  return el;
}

function ezaIcon(name, isDir) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("eza-icon");

  const path = document.createElementNS(SVG_NS, "path");
  if (isDir) {
    path.setAttribute("fill", "#79c0ff");
    path.setAttribute("d", "M1.5 3A1.5 1.5 0 0 1 3 1.5h3.1l1.4 1.5H13A1.5 1.5 0 0 1 14.5 4.5v8A1.5 1.5 0 0 1 13 14H3a1.5 1.5 0 0 1-1.5-1.5V3Z");
  } else if (name.endsWith(".py")) {
    path.setAttribute("fill", "#ffd43b");
    path.setAttribute("d", "M8 1.5c-2.5 0-2.4 1.1-2.4 1.1v1.2h2.5v.4H4.6S2.5 4 2.5 6.8c0 2.7 1.8 2.6 1.8 2.6h1.1V8.1s-.1-1.8 1.8-1.8h2.5s1.4 0 1.4-1.4V2.9s.2-1.4-3.1-1.4Zm-1.3.8a.5.5 0 1 1 0 1 .5.5 0 0 1 0-1Zm1.3 12.2c2.5 0 2.4-1.1 2.4-1.1v-1.2H7.9v-.4h3.5s2.1.2 2.1-2.6c0-2.7-1.8-2.6-1.8-2.6h-1.1v1.3s.1 1.8-1.8 1.8H6.3s-1.4 0-1.4 1.4v2s-.2 1.4 3.1 1.4Zm1.3-.8a.5.5 0 1 1 0-1 .5.5 0 0 1 0 1Z");
  } else if (name.endsWith(".md")) {
    path.setAttribute("fill", "#7be0c3");
    path.setAttribute("d", "M2 3.5A1.5 1.5 0 0 1 3.5 2h9A1.5 1.5 0 0 1 14 3.5v9a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 2 12.5v-9Zm1.8 7h1.4V7.3l1.3 1.7 1.3-1.7v3.2h1.4V5.5H7.8L6.5 7.2 5.2 5.5H3.8v5Zm7.8 0 1.6-2h-1V5.5H11v3h-1l1.6 2Z");
  } else {
    path.setAttribute("fill", "#a0a7b7");
    path.setAttribute("d", "M3.5 1.5A1.5 1.5 0 0 0 2 3v10a1.5 1.5 0 0 0 1.5 1.5h9A1.5 1.5 0 0 0 14 13V5.2L10.3 1.5H3.5Zm1.2 4.5h6.6v1.2H4.7V6Zm0 2.5h6.6v1.2H4.7V8.5Zm0 2.5h4.4v1.2H4.7V11Z");
  }
  svg.append(path);
  return svg;
}

function renderPermissions(isDir) {
  const frag = document.createDocumentFragment();
  const mode = isDir ? "drwxr-xr-x" : ".rw-r--r--";
  for (const ch of mode) {
    const span = document.createElement("span");
    span.textContent = ch;
    if (ch === "d") span.className = "eza-d";
    else if (ch === "r") span.className = "eza-r";
    else if (ch === "w") span.className = "eza-w";
    else if (ch === "x") span.className = "eza-x";
    else span.className = "eza-dim";
    frag.append(span);
  }
  return frag;
}

function formatSize(value) {
  if (value instanceof Map) return "-";
  const bytes = new TextEncoder().encode(value).length;
  if (bytes >= 1000) return (bytes / 1000).toFixed(1) + "k";
  return String(bytes);
}

function renderEza(entries) {
  // --group-directories-first, alphabetical within each group
  const sorted = [...entries].sort((a, b) => {
    const aDir = a.value instanceof Map ? 0 : 1;
    const bDir = b.value instanceof Map ? 0 : 1;
    if (aDir !== bDir) return aDir - bDir;
    return a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
  });

  const wrap = document.createElement("div");
  wrap.className = "eza-wrap";
  const table = document.createElement("table");
  table.className = "eza-table";
  table.setAttribute("aria-label", "Directory listing");

  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const [label, cls] of [
    ["Permissions", ""],
    ["Size", "num"],
    ["User", ""],
    ["Date Modified", ""],
    ["Name", ""],
  ]) {
    const th = document.createElement("th");
    th.textContent = label;
    if (cls) th.className = cls;
    headRow.append(th);
  }
  thead.append(headRow);
  table.append(thead);

  const tbody = document.createElement("tbody");
  for (const entry of sorted) {
    const isDir = entry.value instanceof Map;
    const tr = document.createElement("tr");

    const tdPerm = document.createElement("td");
    tdPerm.append(renderPermissions(isDir));

    const tdSize = document.createElement("td");
    tdSize.className = isDir ? "num eza-dim" : "num eza-size";
    tdSize.textContent = formatSize(entry.value);

    const tdUser = document.createElement("td");
    tdUser.className = "eza-user";
    tdUser.textContent = "divy";

    const tdDate = document.createElement("td");
    tdDate.className = "eza-date";
    tdDate.textContent = MODIFIED[entry.name] ?? "14 Dec 14:04";

    const tdName = document.createElement("td");
    const btn = button("", (isDir ? "cd " : "cat ") + entry.path);
    btn.replaceChildren(ezaIcon(entry.name, isDir), entry.name + (isDir ? "/" : ""));
    if (isDir) btn.className = "directory";
    else if (entry.name.endsWith(".py")) btn.className = "python";
    tdName.append(btn);

    tr.append(tdPerm, tdSize, tdUser, tdDate, tdName);
    tbody.append(tr);
  }
  table.append(tbody);
  wrap.append(table);
  output.append(wrap);
}

function prompt(el) {
  const user = document.createElement("b");
  user.textContent = "divy@dicey-dev";
  el.className = "prompt";
  el.replaceChildren(user, " " + ["~", ...cwd].join("/"));
  return el;
}

function changeDirectory(parts) {
  cwd = parts;
  prompt(terminal.querySelector(".entry .prompt"));
}

function print(...content) {
  const line = document.createElement("div");
  line.className = "line";
  line.append(...content);
  output.append(line);
  return line;
}

function start() {
  changeDirectory([]);
  output.replaceChildren();
  run("fastfetch", false);
  print(
    "Type ",
    button("help", "help"),
    " or ",
    button("ls", "ls"),
    " to explore. Unknown commands crash the shell and restart it.",
  ).classList.add("hint");
  output.scrollTop = 0;
}

function crash() {
  print("Segmentation fault (core dumped)").classList.add("fault");
  terminal.classList.add("crash");
  input.readOnly = true;
  setTimeout(() => {
    terminal.classList.remove("crash");
    input.readOnly = false;
    start();
  }, 1100);
}

function execute(command, arg) {
  switch (command) {
    case "help":
      return print(
        "ls [path]     list files (eza -lh --group-directories-first --icons=auto)\ncd [dir]      change directory (.. goes up, ~ goes home)\npwd           show current path\ncat <file>    read a file\npython zen.py run the easter egg\nfastfetch     display profile\nclear         clear terminal\n\nTab completes names. ↑ and ↓ recall commands.",
      );
    case "clear":
      return output.replaceChildren();
    case "pwd":
      return print(["~", ...cwd].join("/"));
    case "fastfetch": {
      const card = document.createElement("img");
      card.alt =
        "divy@dicey-dev · Arch btw · Tangled backends + slop ui · @omacom · @corridor · polyglot wannabe";
      card.width = 780;
      card.height = 324;
      card.src = "assets/fastfetch-dark.svg";
      return output.append(card);
    }
  }
  const target = lookup(arg ?? (command === "cd" ? "~" : "."));
  if (!target) return crash();
  const { parts, value } = target;
  if (command === "cd" && value instanceof Map) return changeDirectory(parts);
  if (command === "ls") {
    if (value instanceof Map) {
      const entries = [];
      for (const [name, child] of value) {
        entries.push({ name, value: child, path: ["~", ...parts, name].join("/") });
      }
      return renderEza(entries);
    }
    const name = parts.at(-1);
    return renderEza([{ name, value, path: ["~", ...parts].join("/") }]);
  }
  if (command === "python" && parts.join("/") === "zen.py") return print(zen);
  if (command === "cat" && typeof value === "string") {
    print(value);
    if (parts[0] === "projects") {
      const repo = document.getElementById(parts[1]);
      const link = document.createElement("a");
      link.href = "#" + repo.id;
      link.textContent = "View " + repo.id + " ↓";
      print(link);
    }
    return;
  }
  crash();
}

function run(raw, remember = true) {
  if (input.readOnly || !raw.trim()) return;
  const line = raw.trim();
  if (remember) {
    historyLines.push(line);
    historyIndex = historyLines.length;
  }
  print(prompt(document.createElement("span")), line);
  const [command, arg, extra] = line.split(/\s+/);
  if (extra || (arg && !["cd", "ls", "cat", "python"].includes(command))) crash();
  else execute(command, arg);
  output.scrollTop = output.scrollHeight;
}

function complete() {
  const match = input.value.match(/^(cd|ls|cat|python)\s+(.*\/)?([^/\s]*)$/);
  if (!match) return;
  const [, command, prefix = "", stub] = match;
  const dir = lookup(prefix)?.value;
  if (!(dir instanceof Map)) return;
  const names = [...dir.keys()].filter((name) => name.startsWith(stub));
  if (names.length === 1) {
    input.value = command + " " + prefix + names[0] + (dir.get(names[0]) instanceof Map ? "/" : "");
  }
}

input.addEventListener("keydown", (event) => {
  if (event.isComposing || input.readOnly) return;
  if (event.key === "Enter") {
    run(input.value);
    input.value = "";
  } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
    event.preventDefault();
    historyIndex = Math.min(
      historyLines.length,
      Math.max(0, historyIndex + (event.key === "ArrowUp" ? -1 : 1)),
    );
    input.value = historyLines[historyIndex] ?? "";
  } else if (event.key === "Tab" && input.value && !event.shiftKey) {
    const before = input.value;
    complete();
    if (before !== input.value) event.preventDefault();
  }
});

output.addEventListener("click", (event) => {
  if (!event.target.closest("a,button") && !window.getSelection().toString())
    input.focus({ preventScroll: true });
});
start();

if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  for (const clip of document.querySelectorAll("video")) clip.autoplay = true;
}
