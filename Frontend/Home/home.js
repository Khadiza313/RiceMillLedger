async function loadHome() {
  const res = await fetch("/api/home");

  if (res.status === 401) {
    window.location.href = "../Login/login.html";
    return;
  }

  const data = await res.json();
  document.getElementById("welcome").textContent = "Welcome, " + data.user;
  document.getElementById("purchase").textContent = data.purchase + " BDT";
  document.getElementById("sales").textContent = data.sales + " BDT";
}

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST" });
  window.location.href = "../Login/login.html";
});

loadHome();