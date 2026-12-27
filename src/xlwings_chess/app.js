const BUSY_TIMEOUT_MS = 10_000;

const el = (id) => document.getElementById(`chess-${id}`);
const setup = el("setup");
const controls = document.querySelectorAll(".chess-page button");

let pieces = {};
let game = null;
let busy = false;

// Extend the moves to the bottom of the task pane, except for the page's margin of 1rem.
// Not with CSS, as nested scroll areas with a flexible height are unreliable on macOS.
function fitMoves() {
  const list = el("moves");
  const margin = parseFloat(getComputedStyle(document.documentElement).fontSize);
  list.style.height = `${window.innerHeight - list.getBoundingClientRect().top - margin}px`;
  list.scrollTop = list.scrollHeight;
}

function showError(err) {
  // Drop the exception class, e.g., "XlwingsError: "
  el("error").textContent = err ? err.message.replace(/^[\w.]+Error: /, "") : "";
  el("error").hidden = !err;
  fitMoves();
}

function image(symbol) {
  const img = document.createElement("img");
  img.src = pieces[symbol];
  img.alt = "";
  return img;
}

// Chess symbols are uppercase for White and lowercase for Black
const symbolOf = (piece, color) => (color === "White" ? piece.toUpperCase() : piece);

// The pieces that a player has captured from the opponent, and the lead in points, if any
function renderCaptures(target, opponent, lead) {
  const captured = game.captured[opponent];
  target.replaceChildren();
  if (captured.length) {
    const tile = document.createElement("span");
    tile.className = "chess-captured";
    tile.append(...captured.map((piece) => image(symbolOf(piece, opponent))));
    target.append(tile);
  }
  if (lead > 0) {
    const text = document.createElement("span");
    text.textContent = `+${lead}`;
    target.append(text);
  }
}

function renderMoves() {
  const rows = [];
  for (let i = 0; i < game.moves.length; i += 2) {
    const row = document.createElement("li");
    const texts = [`${i / 2 + 1}.`, game.moves[i], game.moves[i + 1] ?? ""];
    row.append(
      ...texts.map((text) => {
        const span = document.createElement("span");
        span.textContent = text;
        return span;
      }),
    );
    rows.push(row);
  }
  const list = el("moves");
  list.replaceChildren(...rows);
  list.hidden = !rows.length;
  el("no-moves").hidden = rows.length > 0;
  rows.at(-1)?.children[game.moves.length % 2 ? 1 : 2].classList.add("chess-last");
  fitMoves();
}

function updateControls() {
  for (const control of controls) control.disabled = busy;
  if (!game || busy) return;
  el("hint").disabled = !game.is_human_turn;
  el("undo").disabled = !game.can_undo;
}

function showSetup(visible) {
  setup.hidden = !visible;
  el("game").hidden = visible;
  el("cancel").hidden = !game;
  fitMoves();
}

function render(newGame) {
  const hadGame = game !== null;
  game = newGame;
  updateControls();
  if (!game) {
    showSetup(true);
    return;
  }
  const computer = game.human === "White" ? "Black" : "White";
  // The sheet shows whose turn it is. The page only updates after the computer has moved.
  el("title").textContent = game.is_over ? game.status : "Chess";
  el("level").textContent = game.level;
  el("level").hidden = game.is_over;
  el("help").hidden = game.moves.length > 1;
  el("computer-icon").src = pieces[symbolOf("k", computer)];
  el("human-icon").src = pieces[symbolOf("k", game.human)];
  renderCaptures(el("computer-captures"), game.human, -game.lead);
  renderCaptures(el("human-captures"), computer, game.lead);
  // Hidden elements can't scroll, so show the game before the moves are rendered
  if (!hadGame) showSetup(false);
  renderMoves();
}

// Only one script runs at a time: wait for a click on the board that's still being
// handled, e.g., while the computer is thinking
async function runScript(name, args = []) {
  const start = Date.now();
  while (true) {
    try {
      return await xlwings.runScript(name, args);
    } catch (err) {
      const isBusy = err.message.includes("Another script is running");
      if (!isBusy || Date.now() - start > BUSY_TIMEOUT_MS) throw err;
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
  }
}

async function update(name, args) {
  if (busy) return false;
  busy = true;
  showError(null);
  updateControls();
  try {
    render(await runScript(name, args));
    return true;
  } catch (err) {
    showError(err);
    return false;
  } finally {
    busy = false;
    updateControls();
  }
}

setup.addEventListener("submit", async (event) => {
  event.preventDefault();
  const options = new FormData(setup);
  if (await update("new_game", [options.get("color"), options.get("level")])) {
    showSetup(false);
  }
});
el("cancel").addEventListener("click", () => showSetup(false));
el("new").addEventListener("click", () => showSetup(true));
el("hint").addEventListener("click", () => update("show_hint"));
el("undo").addEventListener("click", () => update("undo_move"));

window.addEventListener("resize", fitMoves);

try {
  pieces = await runScript("get_pieces");
  for (const img of document.querySelectorAll(".chess-page [data-piece]")) {
    img.src = pieces[img.dataset.piece];
  }
  // Clicks on the board are handled in Python, which saves the game in A12
  await xlwings.on(
    "sheet.changed",
    { sheet: "Chess", range: "A12", include_own_changes: true },
    {
      script: "get_game",
      callback: (event, result) => {
        showError(null);
        render(result);
      },
      onError: showError,
    },
  );
  render(await runScript("get_game"));
} catch (err) {
  showError(err);
}
