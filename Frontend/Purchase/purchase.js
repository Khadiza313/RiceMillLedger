const form = document.getElementById("purchaseForm");
const list = document.getElementById("purchaseList");
const supplierSelect = document.getElementById("supplier");
const kgInput = document.getElementById("kg");
const rateInput = document.getElementById("rate");
const paidInput = document.getElementById("paid");

document.getElementById("date").value = new Date().toISOString().slice(0, 10);

async function api(url, options) {
  const res = await fetch(url, options);
  if (res.status === 401) {
    window.location.href = "../Login/login.html";
    throw new Error("Not logged in");
  }
  const data = await res.json();
  if (!res.ok) {
    alert(data.error);
    throw new Error(data.error);
  }
  return data;
}

// Show live total and due while typing
function updateCalc() {
  const total = (Number(kgInput.value) || 0) * (Number(rateInput.value) || 0);
  const due = total - (Number(paidInput.value) || 0);
  document.getElementById("total").textContent = total.toFixed(2);
  document.getElementById("due").textContent = due.toFixed(2);
}
[kgInput, rateInput, paidInput].forEach(el => el.addEventListener("input", updateCalc));

async function loadSuppliers() {
  const suppliers = await api("/api/suppliers");
  suppliers.forEach(s => {
    const option = document.createElement("option");
    option.value = s.id;
    option.textContent = s.name;
    supplierSelect.appendChild(option);
  });
}

async function loadPurchases() {
  const purchases = await api("/api/purchases");
  list.innerHTML = "";

  purchases.forEach(p => {
    const total = p.kg * p.rate;
    const row = list.insertRow();

    [p.date, p.supplier_name, p.item, p.kg, (p.kg / 40).toFixed(2),
     p.rate, total.toFixed(2), p.paid, (total - p.paid).toFixed(2)
    ].forEach(value => {
      row.insertCell().textContent = value;
    });

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", async () => {
      if (!confirm("Delete this purchase?")) return;
      await api("/api/purchases/" + p.id, { method: "DELETE" });
      loadPurchases();
    });
    row.insertCell().appendChild(button);
  });
}

form.addEventListener("submit", async e => {
  e.preventDefault();

  await api("/api/purchases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      date: document.getElementById("date").value,
      supplier_id: supplierSelect.value,
      item: document.getElementById("item").value,
      kg: kgInput.value,
      rate: rateInput.value,
      paid: paidInput.value || 0
    })
  });

  form.reset();
  document.getElementById("date").value = new Date().toISOString().slice(0, 10);
  updateCalc();
  loadPurchases();
});

loadSuppliers();
loadPurchases();
updateCalc();