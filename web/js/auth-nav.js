/* Shared nav auth state: shows "Login" or "<email> — Logout" on every page. */
const AUTH_API = "http://127.0.0.1:8000/api/auth";

const getToken = () => localStorage.getItem("asm_token");
const clearToken = () => localStorage.removeItem("asm_token");

async function refreshAuthNav() {
  const link = document.getElementById("nav-auth");
  if (!link) return;
  const token = getToken();
  if (!token) {
    link.textContent = "Login";
    link.href = "login.html";
    link.title = "";
    return;
  }
  try {
    const res = await fetch(`${AUTH_API}/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const user = await res.json();
    link.textContent = `${user.email} — Logout`;
    link.href = "#";
    link.title = "Click to sign out";
    link.onclick = (e) => { e.preventDefault(); doLogout(); };
  } catch {
    clearToken();                     // expired/invalid token -> back to Login
    link.textContent = "Login";
    link.href = "login.html";
    link.title = "";
  }
}

async function doLogout() {
  const token = getToken();
  if (token) {
    await fetch(`${AUTH_API}/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {});
    clearToken();
  }
  window.location.href = "login.html";
}

refreshAuthNav();
