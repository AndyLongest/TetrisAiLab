const panelsEl = document.querySelector("#panels");
const template = document.querySelector("#panelTemplate");
const addPanelBtn = document.querySelector("#addPanelBtn");
const playAllBtn = document.querySelector("#playAllBtn");
const restartAllBtn = document.querySelector("#restartAllBtn");

const pieceTypes = ["I", "O", "T", "S", "Z", "J", "L"];
const nesFramesPerGridcell = [48, 43, 38, 33, 28, 23, 18, 13, 8, 6, 5, 5, 5, 4, 4, 4, 3, 3, 3, 2];
const shapes = {
  I: [[[0, 0], [1, 0], [2, 0], [3, 0]], [[0, 0], [0, 1], [0, 2], [0, 3]]],
  O: [[[0, 0], [1, 0], [0, 1], [1, 1]]],
  T: [[[0, 1], [1, 0], [1, 1], [2, 1]], [[0, 1], [1, 0], [1, 1], [1, 2]], [[0, 0], [1, 0], [1, 1], [2, 0]], [[0, 0], [0, 1], [0, 2], [1, 1]]],
  S: [[[0, 1], [1, 0], [1, 1], [2, 0]], [[0, 0], [0, 1], [1, 1], [1, 2]]],
  Z: [[[0, 0], [1, 0], [1, 1], [2, 1]], [[0, 1], [0, 2], [1, 0], [1, 1]]],
  J: [[[0, 0], [0, 1], [1, 1], [2, 1]], [[0, 2], [1, 0], [1, 1], [1, 2]], [[0, 0], [1, 0], [2, 0], [2, 1]], [[0, 0], [0, 1], [0, 2], [1, 0]]],
  L: [[[0, 1], [1, 1], [2, 0], [2, 1]], [[0, 0], [1, 0], [1, 1], [1, 2]], [[0, 0], [0, 1], [1, 0], [2, 0]], [[0, 0], [0, 1], [0, 2], [1, 2]]],
};

let panels = [];
let userPanelId = null;

function emptyBoard() {
  return Array.from({ length: 20 }, () => Array(10).fill(null));
}

function cloneBoard(board) {
  return board.map((row) => row.slice());
}

function makeCells(boardEl) {
  boardEl.innerHTML = "";
  for (let i = 0; i < 200; i += 1) {
    const cell = document.createElement("div");
    cell.className = "cell";
    boardEl.appendChild(cell);
  }
}

function draw(boardEl, board, active = []) {
  const activeMap = new Map(active.map(({ x, y, piece }) => [`${x},${y}`, piece]));
  boardEl.querySelectorAll(".cell").forEach((cell, i) => {
    const y = Math.floor(i / 10);
    const x = i % 10;
    const piece = activeMap.get(`${x},${y}`) || board[y][x];
    cell.className = "cell";
    if (piece) cell.classList.add("filled", `piece-${piece}`);
  });
}

function collides(board, piece, rotation, x, y) {
  return shapes[piece][rotation % shapes[piece].length].some(([dx, dy]) => {
    const bx = x + dx;
    const by = y + dy;
    return bx < 0 || bx >= 10 || by >= 20 || (by >= 0 && board[by][bx]);
  });
}

function cellsFor(piece, rotation, x, y) {
  return shapes[piece][rotation % shapes[piece].length]
    .map(([dx, dy]) => ({ x: x + dx, y: y + dy, piece }))
    .filter(({ y: cy }) => cy >= 0 && cy < 20);
}

function dropY(board, piece, rotation, x) {
  let y = -4;
  while (!collides(board, piece, rotation, x, y + 1)) y += 1;
  return y;
}

function clearLines(board) {
  let lines = 0;
  for (let y = 19; y >= 0; y -= 1) {
    if (board[y].every(Boolean)) {
      board.splice(y, 1);
      board.unshift(Array(10).fill(null));
      lines += 1;
      y += 1;
    }
  }
  return lines;
}

function bagGenerator() {
  let bag = [];
  return () => {
    if (!bag.length) bag = pieceTypes.slice().sort(() => Math.random() - 0.5);
    return bag.pop();
  };
}

function drawPiecePreview(el, piece) {
  el.innerHTML = "";
  if (!piece) return;
  const cells = shapes[piece][0];
  const minX = Math.min(...cells.map(([x]) => x));
  const maxX = Math.max(...cells.map(([x]) => x));
  const minY = Math.min(...cells.map(([, y]) => y));
  const maxY = Math.max(...cells.map(([, y]) => y));
  const size = 10;
  const gap = 2;
  const width = (maxX - minX + 1) * (size + gap) - gap;
  const height = (maxY - minY + 1) * (size + gap) - gap;
  const offsetX = Math.floor((50 - width) / 2);
  const offsetY = Math.floor((34 - height) / 2);
  cells.forEach(([x, y]) => {
    const cell = document.createElement("span");
    cell.className = `mini-cell piece-${piece}`;
    cell.style.left = `${offsetX + (x - minX) * (size + gap)}px`;
    cell.style.top = `${offsetY + (y - minY) * (size + gap)}px`;
    el.appendChild(cell);
  });
}

function flashHardDrop(panel) {
  const badge = panel.node.querySelector(".drop-badge");
  if (!badge) return;
  badge.classList.remove("show");
  void badge.offsetWidth;
  badge.classList.add("show");
}

function replayColors(replay, targetIndex) {
  const colors = emptyBoard();
  for (let i = 0; i <= targetIndex; i += 1) {
    const step = replay.steps[i];
    if (!step) continue;
    for (let y = 0; y < 20; y += 1) {
      for (let x = 0; x < 10; x += 1) {
        if (!step.board_after[y][x]) colors[y][x] = null;
        else if (!step.board_before[y][x] || !colors[y][x]) colors[y][x] = step.current_piece;
      }
    }
  }
  return colors;
}

function sleep(ms, token, panel) {
  return new Promise((resolve) => setTimeout(() => resolve(token === panel.animationToken), ms));
}

function gravityDelay(panel, step) {
  const level = Math.min(29, Math.floor((step.total_lines || 0) / 10));
  const frames = level >= 29 ? 1 : nesFramesPerGridcell[Math.min(level, nesFramesPerGridcell.length - 1)];
  const pace = Number(panel.node.querySelector(".pace-input").value);
  return Math.max(18, Math.round((frames / 60) * 1000 / Math.max(0.7, pace / 3)));
}

function inputDelay(panel) {
  const pace = Number(panel.node.querySelector(".pace-input").value);
  return Math.max(14, 48 - pace * 3);
}

function safeRotationPosition(board, piece, rotation, x, y, targetX) {
  const candidates = [];
  for (let cy = y; cy >= 0; cy -= 1) {
    candidates.push([x, cy], [targetX, cy]);
    if (x !== targetX) candidates.push([x + Math.sign(targetX - x), cy]);
  }
  return candidates.find(([cx, cy]) => !collides(board, piece, rotation, cx, cy)) || [x, y];
}

function targetXForRow(startX, targetX, y, targetY) {
  if (targetY <= 0) return targetX;
  const lateralWindow = Math.max(1, Math.floor(targetY * 0.55));
  const t = Math.max(0, Math.min(1, y / lateralWindow));
  return Math.round(startX + (targetX - startX) * t);
}

async function animateReplayStep(panel, step, token) {
  const boardEl = panel.node.querySelector(".board");
  const baseBoard = replayColors(panel.replay, panel.replayIndex - 1);
  const board = step.board_before.map((row) => row.slice());
  const piece = step.current_piece;
  const rotation = step.action.rotation;
  const targetX = step.action.x;
  const startX = 3;
  const targetY = dropY(board, piece, rotation, targetX);
  const gDelay = gravityDelay(panel, step);
  const iDelay = inputDelay(panel);
  let x = startX;
  let y = 0;

  draw(boardEl, baseBoard, cellsFor(piece, 0, x, y));
  if (!(await sleep(180, token, panel))) return false;

  const driftRows = Math.min(targetY, dropY(board, piece, 0, x), Math.max(1, Math.floor(targetY * 0.18)));
  for (y = 1; y <= driftRows; y += 1) {
    draw(boardEl, baseBoard, cellsFor(piece, 0, x, y));
    if (!(await sleep(gDelay, token, panel))) return false;
  }
  y = Math.max(0, driftRows);

  for (let r = 1; r <= rotation; r += 1) {
    [x, y] = safeRotationPosition(board, piece, r, x, y, targetX);
    draw(boardEl, baseBoard, cellsFor(piece, r, x, y));
    if (!(await sleep(Math.min(60, gDelay), token, panel))) return false;
  }

  while (y < targetY || x !== targetX) {
    const grounded = collides(board, piece, rotation, x, y + 1);
    if (grounded && y >= targetY - 1) break;
    const desiredX = y >= targetY ? targetX : targetXForRow(startX, targetX, y, targetY);
    let delta = desiredX - x;
    while (delta) {
      const nextX = x + Math.sign(delta);
      if (collides(board, piece, rotation, nextX, y)) break;
      x = nextX;
      draw(boardEl, baseBoard, cellsFor(piece, rotation, x, y));
      if (!(await sleep(iDelay, token, panel))) return false;
      delta = desiredX - x;
    }
    if (y < targetY && !collides(board, piece, rotation, x, y + 1)) {
      y += 1;
      draw(boardEl, baseBoard, cellsFor(piece, rotation, x, y));
      if (!(await sleep(gDelay, token, panel))) return false;
    } else if (x !== targetX) {
      if (collides(board, piece, rotation, x, y + 1)) break;
      const nextX = x + Math.sign(targetX - x);
      if (!collides(board, piece, rotation, nextX, y)) x = nextX;
      else if (!collides(board, piece, rotation, targetX, y)) x = targetX;
      else break;
      draw(boardEl, baseBoard, cellsFor(piece, rotation, x, y));
      if (!(await sleep(iDelay, token, panel))) return false;
    } else {
      break;
    }
  }
  draw(boardEl, replayColors(panel.replay, panel.replayIndex));
  return sleep(70, token, panel);
}

function createPanel() {
  if (panels.length >= 3) return;
  const id = crypto.randomUUID();
  const node = template.content.firstElementChild.cloneNode(true);
  const panel = { id, node, mode: "replay", replay: null, replayIndex: 0, playing: false, timer: null, animationToken: 0, user: null };
  panels.push(panel);
  panelsEl.appendChild(node);
  makeCells(node.querySelector(".board"));
  wirePanel(panel);
  updateLayout();
  resetUserGame(panel);
  renderPanel(panel);
}

function wirePanel(panel) {
  panel.node.querySelector(".file-input").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    panel.replay = JSON.parse(await file.text());
    panel.replayIndex = 0;
    setMode(panel, "replay");
  });
  panel.node.querySelectorAll(".mode-btn").forEach((button) => button.addEventListener("click", () => setMode(panel, button.dataset.mode)));
  panel.node.querySelector(".remove-btn").addEventListener("click", () => removePanel(panel));
  panel.node.querySelector(".restart-btn").addEventListener("click", () => restartPanel(panel));
  panel.node.querySelector(".step-btn").addEventListener("click", () => stepPanel(panel));
  panel.node.querySelector(".play-btn").addEventListener("click", () => togglePanel(panel));
}

function setMode(panel, mode) {
  if (mode === "user") {
    if (userPanelId && userPanelId !== panel.id) return;
    userPanelId = panel.id;
    resetUserGame(panel);
  } else if (userPanelId === panel.id) {
    userPanelId = null;
  }
  panel.mode = mode;
  panel.node.querySelectorAll(".mode-btn").forEach((button) => button.classList.toggle("active", button.dataset.mode === mode));
  renderPanel(panel);
}

function removePanel(panel) {
  stopPanel(panel);
  if (userPanelId === panel.id) userPanelId = null;
  panels = panels.filter((item) => item !== panel);
  panel.node.remove();
  updateLayout();
}

function updateLayout() {
  const columns = { 1: "minmax(560px, 640px)", 2: "repeat(2, minmax(320px, 1fr))", 3: "repeat(3, minmax(280px, 1fr))" }[panels.length] || "minmax(560px, 640px)";
  panelsEl.style.setProperty("--panel-count", panels.length);
  panelsEl.style.setProperty("--arena-columns", columns);
  panels.forEach((panel, i) => {
    panel.node.querySelector(".slot-label").textContent = `Window ${i + 1}`;
    panel.node.querySelector(".remove-btn").disabled = panels.length === 1;
  });
  addPanelBtn.disabled = panels.length >= 3;
}

function resetUserGame(panel) {
  const nextPiece = bagGenerator();
  panel.user = { board: emptyBoard(), nextPiece, current: nextPiece(), next: nextPiece(), rotation: 0, x: 3, y: 0, score: 0, lines: 0, done: false };
}

function hardDrop(user) {
  while (!collides(user.board, user.current, user.rotation, user.x, user.y + 1)) user.y += 1;
  lockUserPiece(user);
}

function lockUserPiece(user) {
  cellsFor(user.current, user.rotation, user.x, user.y).forEach(({ x, y, piece }) => { user.board[y][x] = piece; });
  const lines = clearLines(user.board);
  user.lines += lines;
  user.score += 1 + lines * lines * 100;
  user.current = user.next;
  user.next = user.nextPiece();
  user.rotation = 0;
  user.x = 3;
  user.y = 0;
  user.done = collides(user.board, user.current, user.rotation, user.x, user.y);
}

function tickUser(panel) {
  const user = panel.user;
  if (!user || user.done) return;
  if (!collides(user.board, user.current, user.rotation, user.x, user.y + 1)) user.y += 1;
  else lockUserPiece(user);
}

function stepPanel(panel) {
  if (panel.mode === "user") tickUser(panel);
  else if (panel.replay) panel.replayIndex = Math.min(panel.replay.steps.length - 1, panel.replayIndex + 1);
  renderPanel(panel);
}

function restartPanel(panel) {
  stopPanel(panel);
  if (panel.mode === "user") resetUserGame(panel);
  panel.replayIndex = 0;
  renderPanel(panel);
}

function stopPanel(panel) {
  panel.playing = false;
  panel.animationToken += 1;
  panel.node.querySelector(".play-btn").textContent = "Play";
  if (panel.timer) clearInterval(panel.timer);
  panel.timer = null;
}

function togglePanel(panel) {
  if (panel.playing) return stopPanel(panel);
  panel.playing = true;
  panel.node.querySelector(".play-btn").textContent = "Pause";
  if (panel.mode === "replay") playReplayPanel(panel);
  else panel.timer = setInterval(() => stepPanel(panel), 1000 / Number(panel.node.querySelector(".pace-input").value));
}

async function playReplayPanel(panel) {
  const token = panel.animationToken;
  while (panel.playing && panel.replay && token === panel.animationToken) {
    const step = panel.replay.steps[panel.replayIndex];
    if (!step) break;
    setReplayStats(panel, step);
    const ok = await animateReplayStep(panel, step, token);
    if (!ok || token !== panel.animationToken) break;
    if (panel.replayIndex >= panel.replay.steps.length - 1) return stopPanel(panel);
    panel.replayIndex += 1;
  }
}

function renderPanel(panel) {
  if (panel.mode === "user") renderUser(panel);
  else renderReplay(panel);
}

function renderReplay(panel) {
  const boardEl = panel.node.querySelector(".board");
  if (!panel.replay) {
    draw(boardEl, emptyBoard());
    setStats(panel, { title: "Load a Replay", score: 0, lines: 0, current: null, next: null });
    return;
  }
  const step = panel.replay.steps[panel.replayIndex];
  draw(boardEl, replayColors(panel.replay, panel.replayIndex));
  setReplayStats(panel, step);
}

function setReplayStats(panel, step) {
  const agent = panel.replay.agent || {};
  setStats(panel, { title: replayTitle(panel.replay), score: step.score, lines: step.total_lines, current: step.current_piece, next: step.next_piece });
}

function replayTitle(replay) {
  const agent = replay.agent || {};
  const run = agent.run_name || replay.metadata?.run_name || "";
  const labels = [
    ["hl_cycle_manual_002_before", "Cycle 002 Before"],
    ["hl_cycle_manual_002_after_transition", "Cycle 002 Rejected Attempt 2"],
    ["hl_cycle_manual_002_after", "Cycle 002 Rejected Attempt 1"],
    ["before", "Before"],
    ["after_transition", "Rejected Attempt 2"],
    ["after", "After"],
  ];
  const match = labels.find(([needle]) => run.includes(needle));
  const prefix = match ? match[1] : (run || "Replay");
  return `${prefix} - ${agent.name || "agent"}`;
}

function renderUser(panel) {
  const user = panel.user;
  const active = user.done ? [] : cellsFor(user.current, user.rotation, user.x, user.y);
  draw(panel.node.querySelector(".board"), user.board, active);
  setStats(panel, { title: user.done ? "User Game Over" : "User Player", score: user.score, lines: user.lines, current: user.current, next: user.next });
}

function setStats(panel, stats) {
  panel.node.querySelector(".panel-title").textContent = stats.title;
  panel.node.querySelector(".score").textContent = stats.score;
  panel.node.querySelector(".lines").textContent = stats.lines;
  drawPiecePreview(panel.node.querySelector(".current-piece"), stats.current);
  drawPiecePreview(panel.node.querySelector(".next-piece"), stats.next);
}

function activeUserPanel() {
  return panels.find((panel) => panel.id === userPanelId);
}

document.addEventListener("keydown", (event) => {
  const panel = activeUserPanel();
  if (!panel || panel.mode !== "user") return;
  const user = panel.user;
  if (!user || user.done) return;
  let handled = true;
  if (event.key === "ArrowLeft" && !collides(user.board, user.current, user.rotation, user.x - 1, user.y)) user.x -= 1;
  else if (event.key === "ArrowRight" && !collides(user.board, user.current, user.rotation, user.x + 1, user.y)) user.x += 1;
  else if (event.key === "ArrowDown") tickUser(panel);
  else if ((event.key === "ArrowUp" || event.key.toLowerCase() === "x") && !collides(user.board, user.current, user.rotation + 1, user.x, user.y)) user.rotation += 1;
  else if (event.code === "Space") hardDrop(user);
  else handled = false;
  if (handled) {
    event.preventDefault();
    renderPanel(panel);
  }
});

addPanelBtn.addEventListener("click", createPanel);
restartAllBtn.addEventListener("click", () => panels.forEach(restartPanel));
playAllBtn.addEventListener("click", () => panels.forEach((panel) => { if (!panel.playing) togglePanel(panel); }));

createPanel();
