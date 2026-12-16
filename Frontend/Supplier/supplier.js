const form = document.getElementById("supplierForm");
const list = document.getElementById("supplierList");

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

async function loadSuppliers() {
  const suppliers = await api("/api/suppliers");
  list.innerHTML = "";

  suppliers.forEach(supplier => {
    const row = list.insertRow();

    [supplier.name, supplier.phone, supplier.address, "0 BDT"].forEach(value => {
      row.insertCell().textContent = value;
    });

    const button = document.createElement("button");
    button.textContent = "Delete";
    button.addEventListener("click", async () => {
      if (!confirm("Delete this supplier?")) return;
      await api("/api/suppliers/" + supplier.id, { method: "DELETE" });
      loadSuppliers();
    });
    row.insertCell().appendChild(button);
  });
}

form.addEventListener("submit", async e => {
  e.preventDefault();

  await api("/api/suppliers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: document.getElementById("name").value,
      phone: document.getElementById("phone").value,
      address: document.getElementById("address").value
    })
  });

  form.reset();
  loadSuppliers();
});

loadSuppliers();