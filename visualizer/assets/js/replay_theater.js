const boardEl = document.querySelector("#board");
const fileInput = document.querySelector("#fileInput");
const restartBtn = document.querySelector("#restartBtn");
const backBtn = document.querySelector("#backBtn");
const playBtn = document.querySelector("#playBtn");
const nextBtn = document.querySelector("#nextBtn");
const speedInput = document.querySelector("#speedInput");
const speedLabel = document.querySelector("#speedLabel");
const timeline = document.querySelector("#timeline");

const pieceClasses = ["piece-I", "piece-O", "piece-T", "piece-S", "piece-Z", "piece-J", "piece-L"];
const nesFramesPerGridcell = [
  48, 43, 38, 33, 28, 23, 18, 13, 8, 6,
  5, 5, 5, 4, 4, 4, 3, 3, 3, 2,
];
const shapes = {
  I: [
    [[0, 0], [1, 0], [2, 0], [3, 0]],
    [[0, 0], [0, 1], [0, 2], [0, 3]],
  ],
  O: [
    [[0, 0], [1, 0], [0, 1], [1, 1]],
  ],
  T: [
    [[0, 1], [1, 0], [1, 1], [2, 1]],
    [[0, 1], [1, 0], [1, 1], [1, 2]],
    [[0, 0], [1, 0], [1, 1], [2, 0]],
    [[0, 0], [0, 1], [0, 2], [1, 1]],
  ],
  S: [
    [[0, 1], [1, 0], [1, 1], [2, 0]],
    [[0, 0], [0, 1], [1, 1], [1, 2]],
  ],
  Z: [
    [[0, 0], [1, 0], [1, 1], [2, 1]],
    [[0, 1], [0, 2], [1, 0], [1, 1]],
  ],
  J: [
    [[0, 0], [0, 1], [1, 1], [2, 1]],
    [[0, 2], [1, 0], [1, 1], [1, 2]],
    [[0, 0], [1, 0], [2, 0], [2, 1]],
    [[0, 0], [0, 1], [0, 2], [1, 0]],
  ],
  L: [
    [[0, 1], [1, 1], [2, 0], [2, 1]],
    [[0, 0], [1, 0], [1, 1], [1, 2]],
    [[0, 0], [0, 1], [1, 0], [2, 0]],
    [[0, 0], [0, 1], [0, 2], [1, 2]],
  ],
};
let replay = null;
let index = 0;
let timer = null;
let playing = false;
let animationToken = 0;
let colorCache = [];

function makeBoard() {
  boardEl.innerHTML = "";
  for (let i = 0; i < 200; i += 1) {
    const cell = document.createElement("div");
    cell.className = "cell";
    boardEl.appendChild(cell);
  }
}

function setText(id, value) {
  document.querySelector(`#${id}`).textContent = value ?? "-";
}

function pieceClass(piece) {
  return `piece-${piece}`;
}

function clearPieceClasses(cell) {
  pieceClasses.forEach((name) => cell.classList.remove(name));
}

function emptyColorBoard() {
  return Array.from({ length: 20 }, () => Array(10).fill(null));
}

function cloneBoard(board) {
  return board.map((row) => row.slice());
}

function makeColorBoard(targetIndex) {
  if (targetIndex < 0 || !colorCache[targetIndex]) return emptyColorBoard();
  return colorCache[targetIndex];
}

function buildColorCache() {
  colorCache = [];
  if (!replay) return;

  let colors = emptyColorBoard();
  replay.steps.forEach((step) => {
    const board = cloneBoard(step.board_before);
    const nextColors = cloneBoard(colors);
    const action = step.action;
    const y = dropY(board, step.current_piece, action.rotation, action.x);
    activeCells(step.current_piece, action.rotation, action.x, y).forEach(([x, cy]) => {
      board[cy][x] = 1;
      nextColors[cy][x] = step.current_piece;
    });

    for (let row = 19; row >= 0; row -= 1) {
      if (board[row].every(Boolean)) {
        board.splice(row, 1);
        board.unshift(Array(10).fill(0));
        nextColors.splice(row, 1);
        nextColors.unshift(Array(10).fill(null));
        row += 1;
      }
    }

    for (let row = 0; row < 20; row += 1) {
      for (let x = 0; x < 10; x += 1) {
        if (!step.board_after[row][x]) nextColors[row][x] = null;
        else if (!nextColors[row][x]) nextColors[row][x] = step.current_piece;
      }
    }

    colors = nextColors;
    colorCache.push(cloneBoard(colors));
  });
}

function drawBoard(board, step, activeCells = [], colorIndex = index) {
  const cells = boardEl.querySelectorAll(".cell");
  const colorBoard = makeColorBoard(colorIndex);
  const activeSet = new Set(activeCells.map(([x, y]) => `${x},${y}`));
  board.flat().forEach((value, i) => {
    const y = Math.floor(i / 10);
    const x = i % 10;
    const cell = cells[i];
    clearPieceClasses(cell);
    const isActive = activeSet.has(`${x},${y}`);
    cell.classList.toggle("filled", Boolean(value || isActive));
    cell.classList.toggle("active", isActive);
    cell.classList.toggle("new", Boolean(value && !step.board_before[y][x]));
    if (value || isActive) cell.classList.add(pieceClass(isActive ? step.current_piece : colorBoard[y][x] || step.current_piece));
  });
}

function draw(step) {
  drawBoard(step.board_after, step, [], index);
}

function currentStep() {
  if (!replay || replay.steps.length === 0) return null;
  return replay.steps[Math.max(0, Math.min(index, replay.steps.length - 1))];
}

function updatePieceChip(id, piece) {
  const el = document.querySelector(`#${id}`);
  el.innerHTML = "";
  pieceClasses.forEach((name) => el.classList.remove(name));
  const cells = shapes[piece][0];
  const minX = Math.min(...cells.map(([x]) => x));
  const maxX = Math.max(...cells.map(([x]) => x));
  const minY = Math.min(...cells.map(([, y]) => y));
  const maxY = Math.max(...cells.map(([, y]) => y));
  const cellSize = 12;
  const gap = 2;
  const width = (maxX - minX + 1) * (cellSize + gap) - gap;
  const height = (maxY - minY + 1) * (cellSize + gap) - gap;
  const offsetX = Math.floor((64 - width) / 2);
  const offsetY = Math.floor((50 - height) / 2);
  cells.forEach(([x, y]) => {
    const cell = document.createElement("span");
    cell.className = `mini-cell ${pieceClass(piece)}`;
    cell.style.left = `${offsetX + (x - minX) * (cellSize + gap)}px`;
    cell.style.top = `${offsetY + (y - minY) * (cellSize + gap)}px`;
    el.appendChild(cell);
  });
}

function render() {
  const step = currentStep();
  if (!replay || !step) return;
  updateHud(step);
  draw(step);
}

function updateHud(step) {
  const agent = replay.agent || {};
  const action = step.action || {};
  const summary = replay.final_summary || {};

  document.querySelector("#title").textContent = replayTitle(replay);
  setText("agent", `${agent.name || "-"} ${agent.version || ""}`.trim());
  setText("seed", replay.seed);
  setText("score", step.score);
  setText("lines", step.total_lines);
  setText("step", `${step.step} / ${replay.steps.length}`);
  setText("action", `rotation ${action.rotation}, x ${action.x}`);
  setText("doneReason", summary.done_reason || "-");
  updatePieceChip("currentPiece", step.current_piece);
  updatePieceChip("nextPiece", step.next_piece);

  const decision = step.decision_info || {};
  setText("reason", decision.reason || decision.method || "-");
  document.querySelector("#breakdown").textContent = decision.score_breakdown
    ? JSON.stringify(decision.score_breakdown, null, 2)
    : JSON.stringify(decision, null, 2);

  timeline.max = Math.max(0, replay.steps.length - 1);
  timeline.value = index;
}

function replayTitle(data) {
  const agent = data.agent || {};
  const run = agent.run_name || data.metadata?.run_name || "";
  const labels = [
    ["hl_cycle_manual_002_before", "Cycle 002 Before"],
    ["hl_cycle_manual_002_after_transition", "Cycle 002 Rejected Attempt 2"],
    ["hl_cycle_manual_002_after", "Cycle 002 Rejected Attempt 1"],
    ["before", "Before"],
    ["after_transition", "Rejected Attempt 2"],
    ["after", "After"],
  ];
  const match = labels.find(([needle]) => run.includes(needle));
  const prefix = match ? match[1] : (run || "Replay Theater");
  return `${prefix} - ${agent.name || "Agent"}`;
}

function stop() {
  playing = false;
  playBtn.textContent = "▶";
  animationToken += 1;
  if (timer) clearInterval(timer);
  timer = null;
}

function sleep(ms, token) {
  return new Promise((resolve) => {
    window.setTimeout(() => resolve(token === animationToken), ms);
  });
}

function collides(board, piece, rotation, x, y) {
  return shapes[piece][rotation % shapes[piece].length].some(([dx, dy]) => {
    const bx = x + dx;
    const by = y + dy;
    return bx < 0 || bx >= 10 || by >= 20 || (by >= 0 && board[by][bx]);
  });
}

function dropY(board, piece, rotation, x) {
  let y = -4;
  while (!collides(board, piece, rotation, x, y + 1)) y += 1;
  return y;
}

function activeCells(piece, rotation, x, y) {
  return shapes[piece][rotation % shapes[piece].length]
    .map(([dx, dy]) => [x + dx, y + dy])
    .filter(([, cy]) => cy >= 0 && cy < 20);
}

function boardWithNoLock(step) {
  return step.board_before.map((row) => row.slice());
}

function paceDurations() {
  const pace = Number(speedInput.value);
  return {
    think: Math.max(160, 760 - pace * 55),
    input: Math.max(18, 58 - pace * 4),
    lock: Math.max(100, 260 - pace * 12),
  };
}

function visualLevel(step) {
  return Math.min(29, Math.floor((step.total_lines || 0) / 10));
}

function gravityDelay(step) {
  const level = visualLevel(step);
  const frames = level >= 29 ? 1 : nesFramesPerGridcell[Math.min(level, nesFramesPerGridcell.length - 1)];
  const pace = Number(speedInput.value);
  return Math.max(18, Math.round((frames / 60) * 1000 / Math.max(0.65, pace / 3)));
}

function shouldMoveThisRow(deltaRemaining, rowsRemaining) {
  if (!deltaRemaining || rowsRemaining <= 0) return false;
  return Math.abs(deltaRemaining) / rowsRemaining >= 0.25;
}

function targetXForRow(startX, targetX, y, targetY) {
  if (targetY <= 0) return targetX;
  const lateralWindow = Math.max(1, Math.floor(targetY * 0.55));
  const t = Math.max(0, Math.min(1, y / lateralWindow));
  return Math.round(startX + (targetX - startX) * t);
}

function safeRotationPosition(board, piece, rotation, x, y, targetX) {
  const candidates = [];
  for (let cy = y; cy >= 0; cy -= 1) {
    candidates.push([x, cy]);
    if (x !== targetX) candidates.push([x + Math.sign(targetX - x), cy]);
    candidates.push([targetX, cy]);
  }
  for (let cy = 0; cy <= y; cy += 1) {
    for (let cx = 0; cx < 10; cx += 1) candidates.push([cx, cy]);
  }
  return candidates.find(([cx, cy]) => !collides(board, piece, rotation, cx, cy)) || null;
}

async function animateStep(step, token) {
  const board = boardWithNoLock(step);
  const action = step.action;
  const piece = step.current_piece;
  const rotation = action.rotation;
  const targetX = action.x;
  const startX = Math.max(0, Math.min(7, Math.floor((10 - 3) / 2)));
  const targetY = dropY(board, piece, rotation, targetX);
  const timing = paceDurations();
  const beforeColorIndex = index - 1;
  const levelDelay = gravityDelay(step);
  const rotateDelay = Math.min(70, levelDelay);
  const thinkingRows = Math.min(
    targetY,
    dropY(board, piece, 0, startX),
    Math.max(1, Math.floor(targetY * 0.18)),
  );

  drawBoard(board, step, activeCells(piece, 0, startX, 0), beforeColorIndex);
  if (!(await sleep(Math.floor(timing.think * 0.45), token))) return false;

  let y = 0;
  for (y = 1; y <= thinkingRows; y += 1) {
    drawBoard(board, step, activeCells(piece, 0, startX, y), beforeColorIndex);
    if (!(await sleep(levelDelay, token))) return false;
  }
  y = Math.max(0, thinkingRows);

  let x = startX;
  for (let r = 1; r <= rotation; r += 1) {
    const safe = safeRotationPosition(board, piece, r, x, y, targetX);
    if (!safe) continue;
    [x, y] = safe;
    drawBoard(board, step, activeCells(piece, r, x, y), beforeColorIndex);
    if (!(await sleep(rotateDelay, token))) return false;
  }

  while (y < targetY || x !== targetX) {
    if (y >= targetY) {
      x = targetX;
      break;
    }
    const rowsRemaining = Math.max(1, targetY - y + 1);
    const rowTargetX = y >= targetY ? targetX : targetXForRow(startX, targetX, y, targetY);
    let delta = rowTargetX - x;
    while (delta && shouldMoveThisRow(delta, rowsRemaining)) {
      const nextX = x + Math.sign(delta);
      if (collides(board, piece, rotation, nextX, y)) break;
      x = nextX;
      drawBoard(board, step, activeCells(piece, rotation, x, y), beforeColorIndex);
      if (!(await sleep(timing.input, token))) return false;
      delta = rowTargetX - x;
    }

    if (y < targetY) {
      if (!collides(board, piece, rotation, x, y + 1)) {
        y += 1;
      } else if (x !== targetX) {
        const stepX = x + Math.sign(targetX - x);
        if (!collides(board, piece, rotation, stepX, y)) {
          x = stepX;
          drawBoard(board, step, activeCells(piece, rotation, x, y), beforeColorIndex);
          if (!(await sleep(timing.input, token))) return false;
          continue;
        }
        if (!collides(board, piece, rotation, targetX, y)) {
          x = targetX;
          drawBoard(board, step, activeCells(piece, rotation, x, y), beforeColorIndex);
          if (!(await sleep(timing.input, token))) return false;
          continue;
        }
        break;
      } else {
        break;
      }
    } else if (x !== targetX) {
      const nextX = x + Math.sign(targetX - x);
      if (!collides(board, piece, rotation, nextX, y)) {
        x = nextX;
        drawBoard(board, step, activeCells(piece, rotation, x, y), beforeColorIndex);
        if (!(await sleep(timing.input, token))) return false;
      } else {
        break;
      }
    }

    drawBoard(board, step, activeCells(piece, rotation, x, y), beforeColorIndex);
    if (!(await sleep(levelDelay, token))) return false;
  }

  draw(step);
  return sleep(timing.lock, token);
}

async function play() {
  if (!replay) return;
  playing = true;
  playBtn.textContent = "Ⅱ";
  const token = animationToken;
  while (playing && replay && token === animationToken) {
    const step = currentStep();
    if (!step) break;
    updateHud(step);
    const completed = await animateStep(step, token);
    if (!completed || token !== animationToken) break;
    if (index >= replay.steps.length - 1) {
      stop();
      break;
    }
    index += 1;
  }
}

function loadReplay(data) {
  if (data.version !== 2) {
    alert("Replay Theater expects visual replay format version 2.");
    return;
  }
  replay = data;
  buildColorCache();
  index = 0;
  stop();
  render();
}

async function loadServerReplay() {
  const params = new URLSearchParams(window.location.search);
  if (params.get("replay") !== "server") return;
  const response = await fetch("/api/replay");
  loadReplay(await response.json());
}

fileInput.addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  loadReplay(JSON.parse(await file.text()));
});

restartBtn.addEventListener("click", () => {
  index = 0;
  render();
});

backBtn.addEventListener("click", () => {
  stop();
  index = Math.max(0, index - 1);
  render();
});

nextBtn.addEventListener("click", () => {
  if (!replay) return;
  stop();
  index = Math.min(replay.steps.length - 1, index + 1);
  render();
});

playBtn.addEventListener("click", () => {
  if (playing) stop();
  else play();
});

speedInput.addEventListener("input", () => {
  speedLabel.textContent = `${speedInput.value}x`;
  if (playing) {
    stop();
    play();
  }
});

timeline.addEventListener("input", () => {
  stop();
  index = Number(timeline.value);
  render();
});

makeBoard();
loadServerReplay();
