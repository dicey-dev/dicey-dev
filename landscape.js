// Synthetic weekly counts keep private activity out of the profile.
const weeks = [
  21, 18, 29, 8, 13, 4, 4, 11, 12, 14, 5, 19, 8, 10, 4, 9, 6, 6, 6, 15, 8, 16, 15, 30, 34, 35, 12, 6, 11, 6,
  5, 5, 1, 0, 15, 24, 19, 8, 29, 13, 18, 39, 12, 14, 10, 12, 27, 14, 6, 4, 5, 5, 2,
];
const peak = Math.max(...weeks);
const ridge = weeks.map((v) => 76 - Math.round((39 * v) / peak));
let selected = -1;
const cv = document.querySelector("canvas"),
  ctx = cv.getContext("2d"),
  r = (x, y, w, h, c) => {
    ctx.fillStyle = c;
    ctx.fillRect(Math.round(x), Math.round(y), w, h);
  };
function draw(t) {
  let seed = 155,
    rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647,
    g = ctx.createLinearGradient(0, 0, 0, 88);
  ["#292450", "#724589", "#ef747d", "#ffb072", "#fbd294"].forEach((c, i) => g.addColorStop(i / 4, c));
  r(0, 0, 424, 110, g);
  for (let i = 0; i < 70; i++) {
    let x = rnd() * 424,
      y = rnd() * 32;
    r(x, y, 1, 1, i % 7 === 0 ? "#ffdec0" : "#eee8ff72");
    if (i % 18 === 0) {
      r(x - 1, y, 3, 1, "#ffcda7");
      r(x, y - 1, 1, 3, "#fff4cf");
    }
  }
  for (let y = -20; y <= 20; y++) {
    let w = Math.round(Math.sqrt(400 - y * y));
    if (![6, 10, 15, 16].includes(y)) r(288 - w, 41 + y, 2 * w, 1, y < 4 ? "#fff4bd" : "#ffdb95");
  }
  for (let i = 0; i < 23; i++) {
    let x = ((rnd() * 496 + t * 0.9) % 496) - 56,
      y = 15 + rnd() * 29;
    for (let j = 0; j < 5; j++)
      r(x + rnd() * 25, y + rnd() * 3, Math.floor(rnd() * 32) + 3, 1, "#ffc6ae44");
  }
  for (let k = 0; k < 2; k++) {
    let walk = 0;
    for (let x = 0; x < 424; x += 2) {
      walk = walk * 0.88 + rnd() * 3 - 1.5;
      let y = 53 + 9 * k + walk + 6 * Math.sin(x / 25 + k) + 4 * Math.cos(x / 9 + k * 2);
      r(x, y, 2, 85 - y, k ? "#704674" : "#ad5779");
    }
  }
  // The foreground ridge interpolates between weekly totals.
  for (let x = 0; x < 424; x++) {
    let i = Math.floor(x / 8),
      j = (x % 8) - 4,
      top = ridge[i],
      neighbor = ridge[Math.max(0, Math.min(52, i + Math.sign(j)))];
    let y = Math.round(top + ((neighbor - top) * Math.abs(j)) / 8);
    r(x, y, 1, 87 - y, "#332b54");
    r(x, y, 1, 2, neighbor > top && j >= 0 ? "#a46783" : "#705077");
    if (x % 2 === 0) r(x, 78 - rnd() * 6, 2, 9, "#222243");
  }
  // Water and sunset reflections.
  for (let y = 82; y < 110; y++) {
    r(0, y, 424, 1, y < 85 ? "#9e567b" : y < 92 ? "#664570" : y < 101 ? "#40355f" : "#282545");
    for (let i = 0; i < 11; i++) r(rnd() * 424, y, 2 + Math.floor(rnd() * 20), 1, "#ed9c9e44");
    r(
      288 + Math.sin(t * 1.8 + y * 21) * 7 - rnd() * 15,
      y,
      Math.floor(8 + rnd() * 22),
      1,
      y % 3 ? "#ffac77" : "#ffe1aa",
    );
  }
  // Silhouettes and the passing boat.
  function pine(x, y, h) {
    r(x, y - h, 2, h, "#181a35");
    for (let j = 0; j < 4; j++) {
      let w = h * (0.07 + j * 0.04);
      for (let k = 0; k <= w; k++) r(x - k, y - h + j * h * 0.17 + k * 1.55, k * 2 + 2, 2, "#181a35");
    }
  }
  for (let x = 0; x < 424; x++) {
    let d = Math.min(x, 423 - x);
    if (d < 105) {
      let y = Math.round(76 + d * 0.34 + Math.sin(x / 9) * 2);
      r(x, y, 1, 111 - y, "#171831");
      if (x % 5 === 0 && d < 82) pine(x, y, Math.round((87 - d) * (0.15 + rnd() * 0.45)));
    }
  }
  let bx = ((t * 3) % 225) + 95;
  r(bx, 96, 15, 2, "#171831");
  r(bx + 2, 98, 11, 1, "#171831");
  r(bx + 4, 93, 6, 3, "#211c34");
  r(bx + 5, 94, 3, 1, "#ffc890");
  r(bx + 9, 88, 1, 6, "#181931");
  r(bx + 9, 88, 3, 1, "#ffb78b");
  if (selected >= 0) {
    let x = selected * 8 + 4,
      y = ridge[selected];
    r(x, 0, 1, 110, "#ffe4be80");
    r(x - 1, y - 1, 3, 3, "#fff9db");
  }
}
const readout = document.querySelector("#readout");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function inspectWeek(i) {
  selected = Math.max(-1, Math.min(weeks.length - 1, i));
  readout.textContent =
    selected < 0
      ? "Higher peaks mean more contributions"
      : "Week " +
        (selected + 1) +
        " · " +
        weeks[selected] +
        (weeks[selected] === 1 ? " contribution" : " contributions");
  draw(reduced.matches ? 0 : performance.now() / 1000);
}
function inspectPointer(event) {
  inspectWeek(Math.floor((event.offsetX * weeks.length) / cv.clientWidth));
}
cv.onpointermove = cv.onpointerdown = inspectPointer;
cv.onpointerleave = (event) => {
  if (event.pointerType === "mouse") inspectWeek(-1);
};
cv.onblur = () => inspectWeek(-1);
cv.onkeydown = (event) => {
  if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
    event.preventDefault();
    inspectWeek(Math.max(0, selected + (event.key === "ArrowRight" ? 1 : -1)));
  }
};
inspectWeek(-1);
if (!reduced.matches)
  setInterval(() => {
    if (!document.hidden) draw(performance.now() / 1000);
  }, 100);
