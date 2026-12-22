// Code written by Claude (AI). Idea and direction: Rubaiya.
// This file only moves text between the page and Python. All rules live in the Python files.
import { loadPyodide } from "./pyodide/pyodide.mjs";

// The Python files the browser needs. They are the real ones from the app.
const MODULES = ["__init__", "models", "money", "einvoice", "intake", "rules", "playground"];
// Ready invoices for the buttons. Only the first one is honest.
const TRICKS = {
  "A good one": ["Pencil Palace", "INV-1", "PO-1", "120.00", "EUR"],
  "25 euros too much": ["Pizza Corner Bonn", "INV-2", "PO-2", "1275.00", "EUR"],
  "Almost the right name": ["Robot Repair Shed", "INV-3", "PO-3", "75.50", "EUR"],
  "Never ordered": ["Pencil Palace", "INV-4", "PO-9", "120.00", "EUR"],
  "Dollars, not euros": ["Pizza Corner Bonn", "INV-5", "PO-2", "1250.00", "USD"],
  "A tricky number": ["Pizza Corner Bonn", "INV-6", "PO-2", "1.250", "EUR"],
};
// The five boxes in the form.
const FIELDS = ["supplier", "invoice_number", "po_number", "amount", "currency"];
// A sign for each answer, so that nobody has to rely on colours alone.
const MARKS = { ok: "✓", problem: "!", skipped: "·" };
// The words on the stamps.
const WORDS = { matched: "Matched", waiting: "Needs review", approved: "Approved", rejected: "Rejected" };

// A short way to say: get me this part of the page.
const find = (id) => document.getElementById(id);
// Everything this visitor has sent so far. It is gone when the page closes.
const pile = [];
let python;
let current;

// Build one small piece of the page.
function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  // textContent, never innerHTML: typed text must stay text.
  if (text !== undefined) element.textContent = text;
  return element;
}

// Build a stamp.
const stamp = (status) => make("span", `stamp ${status}`, WORDS[status]);

// Wait a moment between two questions, so that you can watch the computer think.
function pause() {
  // Some people get dizzy from movement and tell their computer. Then we do not wait and do not
  // move.
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  return new Promise((done) => setTimeout(done, calm ? 0 : 420));
}

// You pressed "Check this invoice".
async function check(event) {
  // Stay on this page.
  event.preventDefault();
  // Collect what you typed.
  const typed = Object.fromEntries(FIELDS.map((name) => [name, find(name).value]));
  // Hand it to Python and get the answers back. This is the only place where they talk about
  // rules.
  const answer = JSON.parse(python.play(JSON.stringify({ invoice: typed, pile })));
  // One invoice at a time, please.
  find("check").disabled = true;
  find("verdict").replaceChildren();
  find("steps").replaceChildren();
  // Show the questions one after the other.
  for (const step of answer.steps) {
    const row = make("li", `is-${step.state}`);
    row.append(make("span", "mark", MARKS[step.state]), make("b", "", step.question), make("p", "", step.answer));
    find("steps").append(row);
    await pause();
  }
  // Python could not read it. You can correct it and try again.
  if (answer.result === "unreadable") {
    find("verdict").append("The computer does not guess. Please write it more clearly and try again.");
    find("check").disabled = false;
    return;
  }
  // Remember this invoice, for the pile.
  current = {
    number: typed.invoice_number.trim(),
    supplier: typed.supplier.trim(),
    po_number: typed.po_number.trim(),
    where: `your pile, number ${pile.length + 1}`,
    rejected: false,
    status: answer.result,
    reason: "All seven answers were fine.",
  };
  // All answers were fine. It goes on the pile without you.
  if (answer.result === "matched") {
    find("verdict").append(stamp("matched"), "Everything fits. Nobody has to look at it.");
    putOnPile();
    return;
  }
  // Something is strange. Now it is your turn.
  find("verdict").append(stamp("waiting"));
  find("reason").value = "";
  find("decision").hidden = false;
  find("reason").focus();
}

// You pressed Approve or Reject.
function decide(event) {
  event.preventDefault();
  // Which of the two buttons was it?
  const verdict = event.submitter.value;
  // No reason, no decision. The same rule as in the app.
  if (!find("reason").value.trim()) return;
  current.status = verdict;
  // A rejected invoice does not use up its order. A corrected one may come later.
  current.rejected = verdict === "rejected";
  current.reason = find("reason").value.trim();
  find("decision").hidden = true;
  find("verdict").replaceChildren(stamp(verdict), "Saved on your pile, with your reason.");
  putOnPile();
}

// Put the invoice on the pile and count again.
function putOnPile() {
  pile.push(current);
  const row = make("li");
  row.append(make("b", "", `${current.number} from ${current.supplier}`), stamp(current.status), current.reason);
  find("pile").append(row);
  // How often did the computer need you?
  const asked = pile.filter((invoice) => invoice.status !== "matched").length;
  find("score").textContent = `Invoices: ${pile.length}. The computer was sure about ${pile.length - asked}, and you decided ${asked}.`;
  find("again").hidden = false;
  find("check").disabled = false;
}

// Throw the pile away and begin with a clean desk.
function startAgain() {
  pile.length = 0;
  find("pile").replaceChildren();
  find("score").textContent = "The pile is empty again.";
  find("again").hidden = true;
}

// Write a ready invoice into the form.
function fill(values) {
  FIELDS.forEach((name, index) => (find(name).value = values[index]));
}

// This runs once, when the page opens.
async function start() {
  // Make one button for every trick.
  for (const [label, values] of Object.entries(TRICKS)) {
    const button = make("button", "", label);
    button.type = "button";
    button.addEventListener("click", () => fill(values));
    find("tricks").append(button);
  }
  // Begin with the 25 euros. You see at once what this is about.
  fill(TRICKS["25 euros too much"]);
  find("invoice").addEventListener("submit", check);
  find("decision").addEventListener("submit", decide);
  find("again").addEventListener("click", startAgain);
  // The Enter key would press Approve. A decision about money needs a real choice of a button.
  find("reason").addEventListener("keydown", (event) => event.key === "Enter" && event.preventDefault());

  // Wake up Python. This takes a few seconds the first time.
  const pyodide = await loadPyodide();
  // Python gets its own small folder inside the browser.
  pyodide.FS.mkdirTree("/home/pyodide/reviewdesk");
  await Promise.all(
    // Fetch all files at the same time and put them into that folder.
    MODULES.map(async (name) => {
      const answer = await fetch(`reviewdesk/${name}.py`);
      if (!answer.ok) throw new Error(`${name}.py is missing`);
      pyodide.FS.writeFile(`/home/pyodide/reviewdesk/${name}.py`, await answer.text());
    }),
  );
  // Now Python knows the rules.
  python = pyodide.pyimport("reviewdesk.playground");
  // Hang the orders on the wall.
  find("orders").replaceChildren(
    ...JSON.parse(python.orders()).map((order) => {
      const note = make("li", "note");
      note.append(make("b", "", order.po_number), make("span", "", order.supplier), make("span", "", order.amount));
      return note;
    }),
  );
  // Ready. The button wakes up.
  find("check").textContent = "Check this invoice";
  find("check").disabled = false;
}

// If the browser is too old, say it clearly and do not just stay silent.
start().catch((error) => {
  console.error(error);
  find("check").textContent = "Python could not start";
  find("verdict").textContent = "This browser could not load Python. Please try a newer browser, or run the app from GitHub.";
});
