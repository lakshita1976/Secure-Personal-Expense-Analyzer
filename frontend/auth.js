fetch("/api/me").then(r => r.ok ? r.json() : null).then(me => {
  if (!me) return;
  const note = document.createElement("p");
  note.className = "session-note";
  note.innerHTML = `You are currently logged in as <b>${me.email}</b>. Continuing here will switch to the new account. <a href="/logout">Log out</a>`;
  document.querySelector(".auth-card h2").after(note);
});

document.getElementById("authForm").onsubmit = async ev => {
  ev.preventDefault();
  const form = ev.target, msg = document.getElementById("msg");
  const body = Object.fromEntries(new FormData(form));
  if (body.confirm !== undefined && body.confirm !== body.password) {
    msg.textContent = "Passwords do not match"; return;
  }
  const btn = form.querySelector("button"); btn.disabled = true;
  try {
    const res = await fetch(form.dataset.endpoint, {method: "POST",
      headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    const out = await res.json();
    if (res.ok) { location.href = "/dashboard"; return; }
    msg.textContent = out.errors.join(". ");
  } catch { msg.textContent = "Cannot reach the server. Check that python app.py is running."; }
  btn.disabled = false;
};
