// Helpers used by Home, Milling and Sales pages.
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

const post = (url, body) => api(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body)
});
const remove = url => api(url, { method: "DELETE" });
const money = n => Number(n).toFixed(2);

// Today's date in the local time zone (YYYY-MM-DD)
function today() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

// Add a table row: text cells + buttons. Each button is { label, onClick, className }
function addRow(tbody, values, buttons) {
  const row = tbody.insertRow();
  values.forEach(v => { row.insertCell().textContent = v; });
  const cell = row.insertCell();
  buttons.forEach(b => {
    const button = document.createElement("button");
    button.textContent = b.label;
    if (b.className) button.className = b.className;
    button.addEventListener("click", b.onClick);
    cell.appendChild(button);
  });
}

// Standard Delete button
const deleteButton = (url, reload) => ({
  label: "Delete",
  className: "delete",
  onClick: async () => {
    if (confirm("Delete this record?")) { await remove(url); reload(); }
  }
});

// "Receive" button that adds money to one row's paid amount
const payButton = (label, url, reload) => ({
  label,
  onClick: async () => {
    const amount = prompt("Amount (BDT)");
    if (amount) { await post(url, { amount }); reload(); }
  }
});