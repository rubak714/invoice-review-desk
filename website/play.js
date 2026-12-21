// Code written by Claude (AI). Idea and direction: Rubaiya.
// This file only moves text between the page and Python. All rules live in the Python files.
import { loadPyodide } from "./pyodide/pyodide.mjs";

const MODULES = ["__init__", "models", "money", "einvoice", "intake", "rules", "playground"];
const TRICKS = {
  "A good one": ["Pencil Palace", "INV-1", "PO-1", "120.00", "EUR"],
  "25 euros too much": ["Pizza Corner Bonn", "INV-2", "PO-2", "1275.00", "EUR"],
  "Almost the right name": ["Robot Repair Shed", "INV-3", "PO-3", "75.50", "EUR"],
  "Never ordered": ["Pencil Palace", "INV-4", "PO-9", "120.00", "EUR"],
  "Dollars, not euros": ["Pizza Corner Bonn", "INV-5", "PO-2", "1250.00", "USD"],
  "A tricky number": ["Pizza Corner Bonn", "INV-6", "PO-2", "1.250", "EUR"],
};
const FIELDS = ["supplier", "invoice_number", "po_number", "amount", "currency"];
const MARKS = { ok: "✓", problem: "!", skipped: "·" };
const WORDS = { matched: "Matched", waiting: "Needs review", approved: "Approved", rejected: "Rejected" };

const find = (id) => document.getElementById(id);
const pile = [];
let python;
let current;

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  // textContent, never innerHTML: typed text must stay text.
  if (text !== undefined) element.textContent = text;
  return element;
}

const stamp = (status) => make("span", `stamp ${status}`, WORDS[status]);

function pause() {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  return new Promise((done) => setTimeout(done, calm ? 0 : 420));
}

async function check(event) {
  event.preventDefault();
  const typed = Object.fromEntries(FIELDS.map((name) => [name, find(name).value]));
  const answer = JSON.parse(python.play(JSON.stringify({ invoice: typed, pile })));
  find("check").disabled = true;
  find("verdict").replaceChildren();
  find("steps").replaceChildren();
  for (const step of answer.steps) {
    const row = make("li", `is-${step.state}`);
    row.append(make("span", "mark", MARKS[step.state]), make("b", "", step.question), make("p", "", step.answer));
    find("steps").append(row);
    await pause();
  }
  if (answer.result === "unreadable") {
    find("verdict").append("The computer does not guess. Please write it more clearly and try again.");
    find("check").disabled = false;
    return;
  }
  current = {
    number: typed.invoice_number.trim(),
    supplier: typed.supplier.trim(),
    po_number: typed.po_number.trim(),
    where: `your pile, number ${pile.length + 1}`,
    rejected: false,
    status: answer.result,
    reason: "All seven answers were fine.",
  };
  if (answer.result === "matched") {
    find("verdict").append(stamp("matched"), "Everything fits. Nobody has to look at it.");
    putOnPile();
    return;
  }
  find("verdict").append(stamp("waiting"));
  find("reason").value = "";
  find("decision").hidden = false;
  find("reason").focus();
}

function decide(event) {
  event.preventDefault();
  const verdict = event.submitter.value;
  if (!find("reason").value.trim()) return;
  current.status = verdict;
  current.rejected = verdict === "rejected";
  current.reason = find("reason").value.trim();
  find("decision").hidden = true;
  find("verdict").replaceChildren(stamp(verdict), "Saved on your pile, with your reason.");
  putOnPile();
}

function putOnPile() {
  pile.push(current);
  const row = make("li");
  row.append(make("b", "", `${current.number} from ${current.supplier}`), stamp(current.status), current.reason);
  find("pile").append(row);
  const asked = pile.filter((invoice) => invoice.status !== "matched").length;
  find("score").textContent = `Invoices: ${pile.length}. The computer was sure about ${pile.length - asked}, and you decided ${asked}.`;
  find("again").hidden = false;
  find("check").disabled = false;
}

function startAgain() {
  pile.length = 0;
  find("pile").replaceChildren();
  find("score").textContent = "The pile is empty again.";
  find("again").hidden = true;
}

function fill(values) {
  FIELDS.forEach((name, index) => (find(name).value = values[index]));
}

async function start() {
  for (const [label, values] of Object.entries(TRICKS)) {
    const button = make("button", "", label);
    button.type = "button";
    button.addEventListener("click", () => fill(values));
    find("tricks").append(button);
  }
  fill(TRICKS["25 euros too much"]);
  find("invoice").addEventListener("submit", check);
  find("decision").addEventListener("submit", decide);
  find("again").addEventListener("click", startAgain);
  // The Enter key would press Approve. A decision about money needs a real choice of a button.
  find("reason").addEventListener("keydown", (event) => event.key === "Enter" && event.preventDefault());

  const pyodide = await loadPyodide();
  pyodide.FS.mkdirTree("/home/pyodide/reviewdesk");
  await Promise.all(
    MODULES.map(async (name) => {
      const answer = await fetch(`reviewdesk/${name}.py`);
      if (!answer.ok) throw new Error(`${name}.py is missing`);
      pyodide.FS.writeFile(`/home/pyodide/reviewdesk/${name}.py`, await answer.text());
    }),
  );
  python = pyodide.pyimport("reviewdesk.playground");
  find("orders").replaceChildren(
    ...JSON.parse(python.orders()).map((order) => {
      const note = make("li", "note");
      note.append(make("b", "", order.po_number), make("span", "", order.supplier), make("span", "", order.amount));
      return note;
    }),
  );
  find("check").textContent = "Check this invoice";
  find("check").disabled = false;
}

start().catch((error) => {
  console.error(error);
  find("check").textContent = "Python could not start";
  find("verdict").textContent = "This browser could not load Python. Please try a newer browser, or run the app from GitHub.";
});
