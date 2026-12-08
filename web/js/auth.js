/* Login + 3-step password reset (Request OTP -> Verify OTP -> Set new password) */
const AUTH = "http://127.0.0.1:8000/api/auth";
const state = { email: "", resetToken: "" };
let resendTimer = null;

// ---------- Small helpers ----------
function show(view) {
  ["login", "reset", "signed"].forEach((v) => {
    document.getElementById(`view-${v}`).hidden = v !== view;
  });
}

function gotoStep(n) {
  for (let i = 1; i <= 3; i++) {
    document.getElementById(`step-${i}`).hidden = i !== n;
    const li = document.querySelector(`#stepper li[data-step="${i}"]`);
    li.classList.toggle("active", i === n);
    li.classList.toggle("done", i < n);
  }
}

function setAlert(id, kind, msg) {
  const el = document.getElementById(id);
  el.hidden = !msg;
  if (msg) { el.className = `alert alert-${kind}`; el.textContent = msg; }
}

async function post(path, body) {
  const res = await fetch(`${AUTH}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

function busy(btn, on, label) {
  if (on) { btn.dataset.label = btn.textContent; btn.disabled = true; btn.textContent = label; }
  else { btn.disabled = false; btn.textContent = btn.dataset.label || btn.textContent; }
}

const isValidEmail = (v) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);

// ---------- Sign in ----------
async function doLogin(e) {
  e.preventDefault();
  const email = document.getElementById("login-email").value.trim().toLowerCase();
  const password = document.getElementById("login-password").value;
  if (!isValidEmail(email)) return setAlert("alert-login", "error", "Enter a valid email address.");
  if (!password) return setAlert("alert-login", "error", "Enter your password.");
  setAlert("alert-login", "error", "");

  const btn = document.getElementById("btn-login");
  busy(btn, true, "Signing in...");
  try {
    const data = await post("/login", { email, password });
    localStorage.setItem("asm_token", data.token);   // raw token -> localStorage
    window.location.href = "index.html";
  } catch (err) {
    setAlert("alert-login", "error", err.message);
    busy(btn, false);
  }
}

// ---------- Reset: step 1 (request OTP) ----------
async function sendCode(e) {
  e.preventDefault();
  const email = document.getElementById("otp-email").value.trim().toLowerCase();
  if (!isValidEmail(email)) return setAlert("alert-reset", "error", "Enter a valid email address.");
  setAlert("alert-reset", "error", "");
  state.email = email;

  const btn = document.getElementById("btn-send");
  busy(btn, true, "Sending...");
  try {
    const data = await post("/forgot-password", { email });
    document.getElementById("otp-target").textContent = email;
    gotoStep(2);
    setAlert("alert-reset", "success", data.message);
    startCountdown(60);
    document.querySelector(".otp-box").focus();
  } catch (err) {
    setAlert("alert-reset", "error", err.message);
  } finally {
    busy(btn, false);
  }
}

// ---------- Reset: step 2 (verify OTP) ----------
const otpBoxes = () => [...document.querySelectorAll(".otp-box")];
const collectOtp = () => otpBoxes().map((b) => b.value).join("");

async function verifyCode(e) {
  e.preventDefault();
  const code = collectOtp();
  if (!/^\d{6}$/.test(code)) return setAlert("alert-reset", "error", "Enter the 6-digit code.");
  setAlert("alert-reset", "error", "");

  const btn = document.getElementById("btn-verify");
  busy(btn, true, "Verifying...");
  try {
    const data = await post("/verify-otp", { email: state.email, code });
    state.resetToken = data.reset_token;
    gotoStep(3);
    document.getElementById("new-password").focus();
  } catch (err) {
    setAlert("alert-reset", "error", err.message);
    otpBoxes().forEach((b) => (b.value = ""));       // clear the failed code
    otpBoxes()[0].focus();
  } finally {
    busy(btn, false);
  }
}

async function resendCode(e) {
  e.preventDefault();
  if (document.getElementById("link-resend").classList.contains("disabled")) return;
  try {
    const data = await post("/forgot-password", { email: state.email });
    setAlert("alert-reset", "success", data.message);
    startCountdown(60);
  } catch (err) {
    setAlert("alert-reset", "error", err.message);
  }
}

function startCountdown(seconds) {
  const note = document.getElementById("resend-note");
  const link = document.getElementById("link-resend");
  let left = seconds;
  link.classList.add("disabled");
  clearInterval(resendTimer);
  const tick = () => {
    note.textContent = left > 0 ? `You can resend the code in ${left}s` : "";
    if (left <= 0) { clearInterval(resendTimer); link.classList.remove("disabled"); }
    left--;
  };
  tick();
  resendTimer = setInterval(tick, 1000);
}

// ---------- Reset: step 3 (new password) ----------
async function resetPassword(e) {
  e.preventDefault();
  const pw1 = document.getElementById("new-password").value;
  const pw2 = document.getElementById("new-password2").value;
  if (pw1.length < 8) return setAlert("alert-reset", "error", "Password must be at least 8 characters.");
  if (pw1 !== pw2) return setAlert("alert-reset", "error", "Passwords do not match.");
  setAlert("alert-reset", "error", "");

  const btn = document.getElementById("btn-reset");
  busy(btn, true, "Saving...");
  try {
    await post("/reset-password", { reset_token: state.resetToken, new_password: pw1 });
    show("login");
    document.getElementById("login-email").value = state.email;
    setAlert("alert-login", "success", "Password updated — sign in with your new password.");
  } catch (err) {
    setAlert("alert-reset", "error", err.message);
  } finally {
    busy(btn, false);
  }
}

// ---------- Enter the reset flow ----------
function openReset() {
  show("reset");
  gotoStep(1);
  setAlert("alert-reset", "error", "");
  const prefill = document.getElementById("login-email").value.trim();
  if (prefill) document.getElementById("otp-email").value = prefill;
  document.getElementById("otp-email").focus();
}

// ---------- Already signed in? ----------
async function checkSession() {
  const token = localStorage.getItem("asm_token");
  if (!token) { show("login"); return; }
  try {
    const res = await fetch(`${AUTH}/me`, { headers: { Authorization: `Bearer ${token}` } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const user = await res.json();
    document.getElementById("signed-email").textContent = user.email;
    setAlert("alert-signed", "success", "Your session is active.");
    show("signed");
  } catch {
    localStorage.removeItem("asm_token");
    show("login");
  }
}

async function logout() {
  const token = localStorage.getItem("asm_token");
  if (token) {
    await fetch(`${AUTH}/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {});
    localStorage.removeItem("asm_token");
  }
  show("login");
  setAlert("alert-login", "success", "Signed out.");
}

// ---------- Wire everything up ----------
document.getElementById("form-login").addEventListener("submit", doLogin);
document.getElementById("link-forgot").addEventListener("click", (e) => {
  e.preventDefault(); openReset();
});
document.getElementById("form-send").addEventListener("submit", sendCode);
document.getElementById("form-verify").addEventListener("submit", verifyCode);
document.getElementById("link-resend").addEventListener("click", resendCode);
document.getElementById("form-reset").addEventListener("submit", resetPassword);
document.getElementById("link-back-email").addEventListener("click", (e) => {
  e.preventDefault(); gotoStep(1);
});
document.getElementById("link-back-login").addEventListener("click", (e) => {
  e.preventDefault(); show("login");
});
document.getElementById("btn-logout").addEventListener("click", logout);

// OTP boxes: auto-advance, backspace goes back, paste distributes the digits
otpBoxes().forEach((box, i, all) => {
  box.addEventListener("input", () => {
    box.value = box.value.replace(/\D/g, "").slice(0, 1);
    if (box.value && i < all.length - 1) all[i + 1].focus();
  });
  box.addEventListener("focus", () => box.select());
  box.addEventListener("keydown", (e) => {
    if (e.key === "Backspace" && !box.value && i > 0) all[i - 1].focus();
  });
  box.addEventListener("paste", (e) => {
    e.preventDefault();
    const digits = (e.clipboardData.getData("text").match(/\d/g) || []).slice(0, all.length);
    digits.forEach((d, j) => (all[j].value = d));
    all[Math.min(digits.length, all.length - 1)].focus();
  });
});

checkSession();
