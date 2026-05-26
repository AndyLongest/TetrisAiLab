const boardEl = document.querySelector("#board");
const fileInput = document.querySelector("#fileInput");
const restartBtn = document.querySelector("#restartBtn");
const stepBtn = document.querySelector("#stepBtn");
const playBtn = document.querySelector("#playBtn");
const speedInput = document.querySelector("#speedInput");
const speedLabel = document.querySelector("#speedLabel");

let replay = null;
let index = 0;
let playing = false;
let timer = null;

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

function draw(board) {
  const cells = boardEl.querySelectorAll(".cell");
  board.flat().forEach((value, i) => {
    cells[i].classList.toggle("filled", Boolean(value));
  });
}

function currentStep() {
  if (!replay || replay.steps.length === 0) return null;
  return replay.steps[Math.min(index, replay.steps.length - 1)];
}

function render() {
  const step = currentStep();
  if (!replay || !step) return;
  const agent = replay.agent || {};
  const action = step.action || {};
  draw(step.board_after);
  setText("agent", `${agent.name || "-"} ${agent.version || ""}`.trim());
  setText("seed", replay.seed);
  setText("step", `${step.step} / ${replay.steps.length}`);
  setText("score", step.score);
  setText("lines", step.total_lines);
  setText("currentPiece", step.current_piece);
  setText("nextPiece", step.next_piece);
  setText("action", `r${action.rotation} x${action.x} id${action.id}`);

  const decision = step.decision_info || {};
  setText("reason", decision.reason || "-");
  document.querySelector("#breakdown").textContent = decision.score_breakdown
    ? JSON.stringify(decision.score_breakdown, null, 2)
    : "-";
}

function stop() {
  playing = false;
  playBtn.textContent = "▶";
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

function play() {
  if (!replay) return;
  playing = true;
  playBtn.textContent = "Ⅱ";
  const fps = Number(speedInput.value);
  timer = setInterval(() => {
    if (index >= replay.steps.length - 1) {
      stop();
      return;
    }
    index += 1;
    render();
  }, 1000 / fps);
}

fileInput.addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const text = await file.text();
  const loaded = JSON.parse(text);
  if (loaded.version !== 2) {
    alert("This viewer expects visual replay format version 2.");
    return;
  }
  replay = loaded;
  index = 0;
  stop();
  render();
});

restartBtn.addEventListener("click", () => {
  index = 0;
  render();
});

stepBtn.addEventListener("click", () => {
  if (!replay) return;
  stop();
  index = Math.min(index + 1, replay.steps.length - 1);
  render();
});

playBtn.addEventListener("click", () => {
  if (playing) stop();
  else play();
});

speedInput.addEventListener("input", () => {
  speedLabel.textContent = `${speedInput.value} fps`;
  if (playing) {
    stop();
    play();
  }
});

makeBoard();
