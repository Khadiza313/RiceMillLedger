const form = document.getElementById("form");
const list = document.getElementById("list");
const fields = ["paddy_kg", "rice_kg", "broken_kg", "bran_kg", "husk_kg"];
const dateInput = document.getElementById("date");
dateInput.value = today();

function showYield() {
  const paddy = Number(document.getElementById("paddy_kg").value) || 0;
  const rice = Number(document.getElementById("rice_kg").value) || 0;
  document.getElementById("yield").textContent = paddy ? (rice / paddy * 100).toFixed(1) : "0";
}
["paddy_kg", "rice_kg"].forEach(id => document.getElementById(id).addEventListener("input", showYield));

async function load() {
  const stock = await api("/api/stock");
  document.getElementById("paddyStock").textContent = stock["Paddy"];

  const rows = await api("/api/millings");
  list.innerHTML = "";
  rows.forEach(m => addRow(list,
    [m.date, m.paddy_kg, m.rice_kg, m.broken_kg, m.bran_kg, m.husk_kg, m.yield_percent + " %"],
    async () => { await remove("/api/millings/" + m.id); load(); }));
}

form.addEventListener("submit", async e => {
  e.preventDefault();
  const body = { date: dateInput.value };
  fields.forEach(f => { body[f] = document.getElementById(f).value || 0; });
  await post("/api/millings", body);
  form.reset();
  dateInput.value = today();
  showYield();
  load();
});

load();