const treeEl = document.querySelector("#tree");
const treeLinksEl = document.querySelector("#treeLinks");
const columnGuideEl = document.querySelector("#columnGuide");
const titleEl = document.querySelector("#title");
const manifestSeedEl = document.querySelector("#manifestSeed");
const activeNodeLabelEl = document.querySelector("#activeNodeLabel");
const playBtn = document.querySelector("#playBtn");
const prevNodeBtn = document.querySelector("#prevNodeBtn");
const nextNodeBtn = document.querySelector("#nextNodeBtn");
const restartNodeBtn = document.querySelector("#restartNodeBtn");
const autoToggle = document.querySelector("#autoToggle");
const intervalLabel = document.querySelector("#intervalLabel");

const shapes = {
  I: [[[0, 0], [1, 0], [2, 0], [3, 0]], [[0, 0], [0, 1], [0, 2], [0, 3]]],
  O: [[[0, 0], [1, 0], [0, 1], [1, 1]]],
  T: [[[0, 1], [1, 0], [1, 1], [2, 1]], [[0, 1], [1, 0], [1, 1], [1, 2]], [[0, 0], [1, 0], [1, 1], [2, 0]], [[0, 0], [0, 1], [0, 2], [1, 1]]],
  S: [[[0, 1], [1, 0], [1, 1], [2, 0]], [[0, 0], [0, 1], [1, 1], [1, 2]]],
  Z: [[[0, 0], [1, 0], [1, 1], [2, 1]], [[0, 1], [0, 2], [1, 0], [1, 1]]],
  J: [[[0, 0], [0, 1], [1, 1], [2, 1]], [[0, 2], [1, 0], [1, 1], [1, 2]], [[0, 0], [1, 0], [2, 0], [2, 1]], [[0, 0], [0, 1], [0, 2], [1, 0]]],
  L: [[[0, 1], [1, 1], [2, 0], [2, 1]], [[0, 0], [1, 0], [1, 1], [1, 2]], [[0, 0], [0, 1], [1, 0], [2, 0]], [[0, 0], [0, 1], [0, 2], [1, 2]]],
};

let manifest = null;
let rootNode = null;
let branchRows = [];
let columns = [];
let currentColumn = 0;
let autoTimer = null;
let playing = true;

function emptyBoard() {
  return Array.from({ length: 20 }, () => Array(10).fill(0));
}

function summaryFor(replayData) {
  const summary = replayData?.final_summary || {};
  return {
    score: Math.round(summary.score || 0),
    lines: summary.lines ?? 0,
    steps: summary.pieces ?? replayData?.steps?.length ?? 0,
  };
}

function nodeSubtitle(node) {
  if (node.training_step !== undefined) return `step ${node.training_step}`;
  if (node.cycle !== undefined) return `cycle ${node.cycle}`;
  if (node.version) return node.version;
  if (node.agent) return node.agent;
  return node.id || "";
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;",
  })[char]);
}

function normalizeNode(rawNode, branch, depth, order) {
  return {
    ...rawNode,
    branchId: branch.id,
    branchLabel: branch.label || branch.id,
    depth,
    order,
    replayData: null,
    loadError: null,
    dom: null,
    boardEl: null,
    metaEl: null,
    index: 0,
    timer: null,
    started: false,
    completed: false,
    lineClearPause: false,
    clearPreviewIndex: null,
    colorBoards: [],
    animationToken: 0,
  };
}

function buildNodes(data) {
  rootNode = normalizeNode(data.root, { id: "root", label: "Root" }, 0, 0);
  rootNode.branchLabel = "Root";
  branchRows = data.branches.map((branch, branchIndex) => {
    const nodes = (branch.nodes || []).map((node, nodeIndex) => (
      normalizeNode(node, branch, nodeIndex + 1, branchIndex)
    ));
    return { ...branch, nodes };
  });

  const maxDepth = branchRows.reduce((max, branch) => Math.max(max, branch.nodes.length), 0);
  columns = [[rootNode]];
  for (let depth = 1; depth <= maxDepth; depth += 1) {
    columns.push(branchRows.map((branch) => branch.nodes[depth - 1]).filter(Boolean));
  }
  return { maxDepth };
}

function renderTree(data) {
  const { maxDepth } = buildNodes(data);
  treeEl.innerHTML = "";
  treeEl.appendChild(treeLinksEl);
  treeEl.appendChild(columnGuideEl);

  const grid = document.createElement("div");
  grid.className = "tree-grid";
  const rowCount = Math.max(1, branchRows.length);
  const displayDepth = Math.max(1, maxDepth);
  grid.style.setProperty("--depth-count", displayDepth);
  treeEl.appendChild(grid);

  const rootEl = makeNodeElement(rootNode, displayDepth === 0);
  rootEl.classList.add("root-node");
  rootEl.style.gridColumn = "1";
  rootEl.style.gridRow = `1 / span ${rowCount}`;
  grid.appendChild(rootEl);

  const rows = branchRows.length ? branchRows : [{ id: "future", label: "Future", nodes: [] }];
  rows.forEach((branch, rowIndex) => {
    for (let depth = 1; depth <= displayDepth; depth += 1) {
      const node = branch.nodes[depth - 1];
      const nodeEl = node ? makeNodeElement(node, depth === displayDepth) : makeEmptyNode(branch, depth);
      if (!node && depth === 1) nodeEl.dataset.branchPlaceholder = branch.id;
      nodeEl.style.gridColumn = String(depth + 1);
      nodeEl.style.gridRow = String(rowIndex + 1);
      grid.appendChild(nodeEl);
    }
  });

  requestAnimationFrame(() => {
    drawTreeLinks();
    updateColumnGuide();
  });
}

function makeNodeElement(node, isBranchEnd) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `tree-node${isBranchEnd ? " branch-end" : ""}`;
  button.dataset.nodeId = node.id;
  button.dataset.depth = String(node.depth);
  button.innerHTML = `
    <div class="node-kicker">${escapeHtml(node.branchLabel)} / ${escapeHtml(nodeSubtitle(node))}</div>
    <div class="mini-board" aria-hidden="true"></div>
    <div class="node-title">${escapeHtml(node.label || node.id)}</div>
    <div class="node-meta">
      <span>score -</span>
      <span>lines -</span>
      <span>steps -</span>
      <span>seed -</span>
    </div>
  `;
  node.dom = button;
  node.boardEl = button.querySelector(".mini-board");
  node.metaEl = button.querySelector(".node-meta");
  drawMiniBoard(node.boardEl, emptyBoard());
  button.addEventListener("click", () => jumpToColumn(node.depth));
  return button;
}

function makeEmptyNode(branch, depth) {
  const div = document.createElement("div");
  div.className = "tree-node empty branch-end";
  div.dataset.depth = String(depth);
  div.innerHTML = `
    <div class="node-kicker">${escapeHtml(branch.label || branch.id)}</div>
    <div class="mini-board empty-mini" aria-hidden="true"></div>
    <div class="node-title">Reserved</div>
    <div class="node-meta"><span>depth ${depth}</span><span>ready</span></div>
  `;
  drawMiniBoard(div.querySelector(".mini-board"), emptyBoard());
  return div;
}

function drawMiniBoard(container, board, step = null, colorBoard = null, active = []) {
  if (!container) return;
  if (container.children.length !== 200) {
    container.innerHTML = "";
    for (let i = 0; i < 200; i += 1) {
      const cell = document.createElement("span");
      cell.className = "mini-cell";
      container.appendChild(cell);
    }
  }
  const cells = container.children;
  const activePiece = step?.current_piece || null;
  const activeMap = new Map(active.map(([x, y, piece]) => [`${x},${y}`, piece]));
  board.flat().forEach((value, i) => {
    const cell = cells[i];
    const y = Math.floor(i / 10);
    const x = i % 10;
    const activeCellPiece = activeMap.get(`${x},${y}`);
    cell.className = "mini-cell";
    if (value || activeCellPiece) {
      cell.classList.add("filled");
      if (activeCellPiece) cell.classList.add("active");
      const piece = activeCellPiece || colorBoard?.[y]?.[x] || activePiece;
      if (piece) cell.classList.add(`piece-${piece}`);
    }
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
    .map(([dx, dy]) => [x + dx, y + dy, piece])
    .filter(([, cy]) => cy >= 0 && cy < 20);
}

function updateNodeMeta(node) {
  if (!node.metaEl) return;
  node.dom.classList.toggle("error", Boolean(node.loadError));
  if (node.loadError) {
    node.metaEl.innerHTML = "<span>missing</span><span>skipped</span>";
    return;
  }
  if (!node.replayData) return;
  if (node.completed) return;
  node.metaEl.innerHTML = `
    <span>score 0</span>
    <span>lines 0</span>
    <span>step 0/${node.replayData.steps?.length || 0}</span>
    <span>seed ${node.replayData.seed ?? "-"}</span>
  `;
}

async function loadReplayForNode(node) {
  if (!node?.replay) {
    node.loadError = "No replay path";
    updateNodeMeta(node);
    return null;
  }
  if (node.replayData || node.loadError) return node.replayData;
  try {
    const response = await fetch(`/api/replay?path=${encodeURIComponent(node.replay)}`);
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || `HTTP ${response.status}`);
    }
    const data = await response.json();
    if (data.version !== 2 || data.format !== "tetris-hl-lab.visual_replay") {
      throw new Error("Replay must be visual replay format v2.");
    }
    node.replayData = data;
    node.index = 0;
    node.colorBoards = buildNodeColorBoards(data);
    const firstStep = data.steps[0];
    drawMiniBoard(node.boardEl, firstStep?.board_before || emptyBoard(), firstStep, null);
  } catch (error) {
    node.loadError = error.message || String(error);
  }
  updateNodeMeta(node);
  return node.replayData;
}

function buildNodeColorBoards(replayData) {
  const boards = [];
  let colors = Array.from({ length: 20 }, () => Array(10).fill(null));
  (replayData.steps || []).forEach((step) => {
    const nextColors = colors.map((row) => row.slice());
    for (let y = 0; y < 20; y += 1) {
      for (let x = 0; x < 10; x += 1) {
        if (!step.board_after[y][x]) {
          nextColors[y][x] = null;
        } else if (!step.board_before[y][x] || !nextColors[y][x]) {
          nextColors[y][x] = step.current_piece;
        }
      }
    }
    colors = nextColors;
    boards.push(colors.map((row) => row.slice()));
  });
  return boards;
}

async function preloadAllNodes() {
  await Promise.all(columns.flat().map((node) => loadReplayForNode(node)));
  requestAnimationFrame(() => {
    drawTreeLinks();
    updateColumnGuide();
  });
}

function startNode(node) {
  if (!node?.replayData || node.timer || node.completed) return;
  node.started = true;
  node.dom.classList.add("started");
  renderNodeFrame(node);
  node.timer = window.setInterval(() => {
    if (!playing || !node.replayData?.steps?.length) return;
    if (node.lineClearPause) {
      node.lineClearPause = false;
      return;
    }
    if (node.index >= node.replayData.steps.length - 1) {
      completeNode(node);
      return;
    }
    const nextIndex = node.index + 1;
    const nextStep = node.replayData.steps[nextIndex];
    if ((nextStep.lines_cleared || 0) > 0 && node.clearPreviewIndex !== nextIndex) {
      node.clearPreviewIndex = nextIndex;
      drawMiniBoard(node.boardEl, nextStep.board_before, nextStep, node.colorBoards[node.index]);
      return;
    }
    node.clearPreviewIndex = null;
    const current = node.replayData.steps[node.index];
    if ((current.lines_cleared || 0) > 0) node.lineClearPause = true;
    node.index += 1;
    animateNodeStep(node);
    checkCurrentColumnCompletion();
  }, 620);
}

function stopNode(node) {
  clearInterval(node.timer);
  node.timer = null;
}

function completeNode(node) {
  stopNode(node);
  node.completed = true;
  const reason = node.replayData?.final_summary?.done_reason;
  node.dom.classList.add(reason === "max_steps" ? "maxed-out" : "game-over");
  renderNodeFrame(node);
  checkCurrentColumnCompletion();
}

function renderNodeFrame(node) {
  const step = node.replayData?.steps?.[node.index];
  if (!step) return;
  drawMiniBoard(node.boardEl, step.board_after, step, node.colorBoards[node.index]);
  const summary = {
    score: Math.round(step.score || 0),
    lines: step.total_lines || 0,
    steps: `${step.step}/${node.replayData.steps.length}`,
  };
  node.metaEl.innerHTML = `
    <span>score ${summary.score}</span>
    <span>lines ${summary.lines}</span>
    <span>step ${summary.steps}</span>
    <span>seed ${node.replayData.seed ?? "-"}</span>
  `;
}

function animateNodeStep(node) {
  const step = node.replayData?.steps?.[node.index];
  if (!step) return;
  node.animationToken += 1;
  const token = node.animationToken;
  const board = step.board_before || emptyBoard();
  const action = step.action || {};
  const piece = step.current_piece;
  const rotation = action.rotation || 0;
  const targetX = action.x || 0;
  const startX = Math.max(0, Math.min(7, Math.floor((10 - 3) / 2)));
  const targetY = dropY(board, piece, rotation, targetX);
  const driftY = Math.max(0, Math.min(targetY, Math.floor(targetY * 0.32)));
  const priorColors = node.colorBoards[Math.max(0, node.index - 1)];

  drawMiniBoard(node.boardEl, board, step, priorColors, activeCells(piece, 0, startX, 0));
  window.setTimeout(() => {
    if (node.animationToken !== token || node.completed) return;
    drawMiniBoard(node.boardEl, board, step, priorColors, activeCells(piece, rotation, targetX, driftY));
  }, 170);
  window.setTimeout(() => {
    if (node.animationToken !== token || node.completed) return;
    renderNodeFrame(node);
  }, 390);
}

async function startColumn(columnIndex) {
  currentColumn = Math.max(0, Math.min(columnIndex, columns.length - 1));
  activeNodeLabelEl.textContent = currentColumn === 0 ? "Root" : `Column ${currentColumn}`;
  document.querySelectorAll(".tree-node.current-column").forEach((node) => node.classList.remove("current-column"));
  (columns[currentColumn] || []).forEach((node) => {
    node.dom?.classList.add("current-column");
    if (node.replayData) startNode(node);
  });
  updateColumnGuide();
  scheduleColumnAdvance();
}

function jumpToColumn(columnIndex) {
  const target = Math.max(0, Math.min(columnIndex, columns.length - 1));
  for (let i = 0; i <= target; i += 1) startColumn(i);
}

function resetPlayback() {
  columns.flat().forEach((node) => {
    stopNode(node);
    node.started = false;
    node.completed = false;
    node.lineClearPause = false;
    node.clearPreviewIndex = null;
    node.index = 0;
    node.animationToken += 1;
    node.dom?.classList.remove("started", "current-column", "game-over", "maxed-out");
    const firstStep = node.replayData?.steps?.[0];
    drawMiniBoard(node.boardEl, firstStep?.board_before || emptyBoard(), firstStep, null);
    updateNodeMeta(node);
  });
  currentColumn = 0;
  startColumn(0);
}

function setPlaying(value) {
  playing = value;
  playBtn.textContent = playing ? "Pause" : "Play";
  if (playing) {
    columns.flat().filter((node) => node.started && !node.timer).forEach(startNode);
    scheduleColumnAdvance();
  } else {
    columns.flat().forEach(stopNode);
    clearTimeout(autoTimer);
  }
}

function scheduleColumnAdvance() {
  clearTimeout(autoTimer);
  if (!playing || !autoToggle.checked || currentColumn >= columns.length - 1) return;
  const seconds = Number(manifest?.auto_advance_seconds || 30);
  autoTimer = window.setTimeout(() => {
    startColumn(currentColumn + 1);
  }, Math.max(1, seconds) * 1000);
}

function checkCurrentColumnCompletion() {
  if (!playing || !autoToggle.checked || currentColumn >= columns.length - 1) return;
  const activeNodes = columns[currentColumn] || [];
  if (!activeNodes.length) return;
  const allDone = activeNodes.every((node) => node.completed || node.loadError || !node.replayData);
  if (allDone) {
    clearTimeout(autoTimer);
    window.setTimeout(() => startColumn(currentColumn + 1), 700);
  }
}

function updateColumnGuide() {
  const nodes = currentColumn === 0
    ? [rootNode?.dom].filter(Boolean)
    : [...treeEl.querySelectorAll(`.tree-node[data-depth="${currentColumn}"]`)];
  if (!nodes.length) {
    columnGuideEl.hidden = true;
    return;
  }
  const treeRect = treeEl.getBoundingClientRect();
  const rects = nodes.map((node) => node.getBoundingClientRect());
  const left = Math.min(...rects.map((rect) => rect.left)) - treeRect.left + treeEl.scrollLeft - 14;
  const top = Math.min(...rects.map((rect) => rect.top)) - treeRect.top + treeEl.scrollTop - 14;
  const right = Math.max(...rects.map((rect) => rect.right)) - treeRect.left + treeEl.scrollLeft + 14;
  const bottom = Math.max(...rects.map((rect) => rect.bottom)) - treeRect.top + treeEl.scrollTop + 14;
  columnGuideEl.hidden = false;
  columnGuideEl.style.left = `${left}px`;
  columnGuideEl.style.top = `${top}px`;
  columnGuideEl.style.width = `${right - left}px`;
  columnGuideEl.style.height = `${bottom - top}px`;
}

function drawTreeLinks() {
  if (!treeLinksEl || !rootNode?.dom) return;
  const treeRect = treeEl.getBoundingClientRect();
  const width = Math.max(treeEl.scrollWidth, treeEl.clientWidth);
  const height = Math.max(treeEl.scrollHeight, treeEl.clientHeight);
  treeLinksEl.setAttribute("width", String(width));
  treeLinksEl.setAttribute("height", String(height));
  treeLinksEl.setAttribute("viewBox", `0 0 ${width} ${height}`);
  treeLinksEl.innerHTML = "";

  branchRows.forEach((branch) => {
    const first = branch.nodes[0]?.dom || treeEl.querySelector(`[data-branch-placeholder="${branch.id}"]`);
    if (first) drawLink(rootNode.dom, first, true);
    for (let i = 0; i < branch.nodes.length - 1; i += 1) {
      drawLink(branch.nodes[i].dom, branch.nodes[i + 1].dom, false);
    }
  });

  function pointFor(element, side) {
    const rect = element.getBoundingClientRect();
    const x = (side === "right" ? rect.right : rect.left) - treeRect.left + treeEl.scrollLeft;
    const y = rect.top - treeRect.top + rect.height / 2 + treeEl.scrollTop;
    return { x, y };
  }

  function drawLink(fromEl, toEl, branching) {
    if (!fromEl || !toEl) return;
    const from = pointFor(fromEl, "right");
    const to = pointFor(toEl, "left");
    const dx = Math.max(90, to.x - from.x);
    const c1 = from.x + dx * (branching ? 0.34 : 0.48);
    const c2 = to.x - dx * 0.38;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${from.x} ${from.y} C ${c1} ${from.y}, ${c2} ${to.y}, ${to.x} ${to.y}`);
    path.setAttribute("class", "tree-link");
    treeLinksEl.appendChild(path);
  }
}

async function loadManifest() {
  const response = await fetch("/api/evolution-tree");
  if (!response.ok) throw new Error("Could not load evolution tree manifest.");
  manifest = await response.json();
  titleEl.textContent = manifest.title || "Evolution Tree";
  manifestSeedEl.textContent = manifest.seed ?? "-";
  const seconds = Number(manifest.auto_advance_seconds || 30);
  intervalLabel.textContent = `${seconds}s`;
  renderTree(manifest);
  await preloadAllNodes();
  await startColumn(0);
}

playBtn.addEventListener("click", () => setPlaying(!playing));
prevNodeBtn.addEventListener("click", () => {
  currentColumn = Math.max(0, currentColumn - 1);
  activeNodeLabelEl.textContent = currentColumn === 0 ? "Root" : `Column ${currentColumn}`;
  document.querySelectorAll(".tree-node.current-column").forEach((node) => node.classList.remove("current-column"));
  (columns[currentColumn] || []).forEach((node) => node.dom?.classList.add("current-column"));
  updateColumnGuide();
  scheduleColumnAdvance();
});
nextNodeBtn.addEventListener("click", () => startColumn(Math.min(columns.length - 1, currentColumn + 1)));
restartNodeBtn.addEventListener("click", resetPlayback);
autoToggle.addEventListener("change", scheduleColumnAdvance);
treeEl.addEventListener("scroll", () => requestAnimationFrame(() => {
  drawTreeLinks();
  updateColumnGuide();
}));
window.addEventListener("resize", () => requestAnimationFrame(() => {
  drawTreeLinks();
  updateColumnGuide();
}));

loadManifest().catch((error) => {
  activeNodeLabelEl.textContent = error.message || String(error);
});
