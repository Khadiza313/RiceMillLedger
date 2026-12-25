const form = document.getElementById("form");
const list = document.getElementById("list");
const dateInput = document.getElementById("date");
dateInput.value = today();

function showCalc() {
  const total = (Number(document.getElementById("kg").value) || 0) * (Number(document.getElementById("rate").value) || 0);
  document.getElementById("total").textContent = money(total);
  document.getElementById("due").textContent = money(total - (Number(document.getElementById("paid").value) || 0));
}
["kg", "rate", "paid"].forEach(id => document.getElementById(id).addEventListener("input", showCalc));

async function load() {
  const stock = await api("/api/stock");
  document.getElementById("stockInfo").textContent =
    "Stock (kg): " + Object.entries(stock).map(([k, v]) => k + " " + v).join(" | ");

  const names = await api("/api/customers");
  const datalist = document.getElementById("customers");
  datalist.innerHTML = "";
  names.forEach(n => {
    const option = document.createElement("option");
    option.value = n;
    datalist.appendChild(option);
  });

  const rows = await api("/api/sales");
  list.innerHTML = "";
  rows.forEach(s => {
    const total = Math.round(s.kg * s.rate * 100) / 100;
    const due = total - s.paid;
    const buttons = [deleteButton("/api/sales/" + s.id, load)];
    if (due > 0) buttons.unshift(payButton("Receive", "/api/sales/" + s.id + "/pay", load));
    addRow(list, [s.date, s.customer_name, s.item, s.kg, s.rate, money(total), s.paid, money(due)], buttons);
  });
}

form.addEventListener("submit", async e => {
  e.preventDefault();
  await post("/api/sales", {
    date: dateInput.value,
    customer_name: document.getElementById("customer").value,
    item: document.getElementById("item").value,
    kg: document.getElementById("kg").value,
    rate: document.getElementById("rate").value,
    paid: document.getElementById("paid").value || 0
  });
  form.reset();
  dateInput.value = today();
  showCalc();
  load();
});

load();