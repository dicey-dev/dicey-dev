// Only virtual files are accessible. A directory is a Map, a file is a string.
const root = new Map([
  [
    "README.md",
    "Explore projects/ with cd and ls, or click a file in the tree. Try cat zen.py and python zen.py.",
  ],
  ["bio.txt", document.querySelector("#bio").textContent],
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

function item(name, value, path) {
  const dir = value instanceof Map;
  const el = button(name + (dir ? "/" : ""), (dir ? "cd " : "cat ") + path);
  if (dir) {
    el.className = "directory";
    el.dataset.path = path;
  } else if (name === "zen.py") el.className = "python";
  return el;
}

function tree(dir, prefix) {
  const list = document.createElement("ul");
  for (const [name, value] of dir) {
    const path = prefix + name;
    const li = document.createElement("li");
    li.append(item(name, value, path));
    if (value instanceof Map) li.append(tree(value, path + "/"));
    list.append(li);
  }
  return list;
}
document.querySelector("#files").append(tree(new Map([["~", root]]), ""));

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
  for (const el of document.querySelectorAll("#files [data-path]")) {
    if (el.dataset.path === ["~", ...cwd].join("/")) el.setAttribute("aria-current", "location");
    else el.removeAttribute("aria-current");
  }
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
    " or explore the file tree. Unknown commands crash the shell and restart it.",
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
        "ls [dir]      list files\ncd [dir]      change directory (.. goes up, ~ goes home)\npwd           show current path\ncat <file>    read a file\npython zen.py run the easter egg\nfastfetch     display profile\nclear         clear terminal\n\nTab completes names. ↑ and ↓ recall commands.",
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
  if (command === "ls" && value instanceof Map) {
    const line = print();
    for (const [name, child] of value) {
      line.append(item(name, child, ["~", ...parts, name].join("/")), "  ");
    }
    return;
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
