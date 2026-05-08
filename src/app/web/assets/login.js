const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const loginTabBtn = document.getElementById("login-tab-btn");
const registerTabBtn = document.getElementById("register-tab-btn");
const sendCodeBtn = document.getElementById("send-code-btn");
const loginBtn = document.getElementById("login-btn");
const registerBtn = document.getElementById("register-btn");

const loginEmailInput = document.getElementById("login-email");
const loginPasswordInput = document.getElementById("login-password");
const registerEmailInput = document.getElementById("register-email");
const verificationCodeInput = document.getElementById("verification-code");
const registerPasswordInput = document.getElementById("register-password");
const registerConfirmPasswordInput = document.getElementById("register-confirm-password");

const errorBox = document.getElementById("error");
const feedbackBox = document.getElementById("login-feedback");

let sendCodeCooldownTimer = null;
let sendCodeCooldownSeconds = 0;

function setError(message = "") {
  errorBox.textContent = message;
}

function setFeedback(message = "") {
  feedbackBox.textContent = message;
}

function setActivePanel(target) {
  const showLogin = target === "login";
  loginForm.hidden = !showLogin;
  registerForm.hidden = showLogin;
  loginTabBtn.classList.toggle("is-active", showLogin);
  registerTabBtn.classList.toggle("is-active", !showLogin);
  loginTabBtn.setAttribute("aria-selected", showLogin ? "true" : "false");
  registerTabBtn.setAttribute("aria-selected", showLogin ? "false" : "true");
  setError("");
}

function normalizeEmail(value) {
  return String(value || "").trim().toLowerCase();
}

function startSendCodeCooldown(seconds = 60) {
  sendCodeCooldownSeconds = seconds;
  sendCodeBtn.disabled = true;
  sendCodeBtn.textContent = `${sendCodeCooldownSeconds}s`;
  if (sendCodeCooldownTimer) {
    window.clearInterval(sendCodeCooldownTimer);
  }
  sendCodeCooldownTimer = window.setInterval(() => {
    sendCodeCooldownSeconds -= 1;
    if (sendCodeCooldownSeconds <= 0) {
      window.clearInterval(sendCodeCooldownTimer);
      sendCodeCooldownTimer = null;
      sendCodeBtn.disabled = false;
      sendCodeBtn.textContent = "发送验证码";
      return;
    }
    sendCodeBtn.textContent = `${sendCodeCooldownSeconds}s`;
  }, 1000);
}

async function doLogin(event) {
  event.preventDefault();
  const email = normalizeEmail(loginEmailInput.value);
  const password = loginPasswordInput.value;
  if (!email || !password) {
    setError("请输入邮箱和密码");
    return;
  }

  loginBtn.disabled = true;
  loginBtn.textContent = "登录中...";
  setError("");

  try {
    const response = await fetch("/auth/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({email, password}),
    });

    if (response.ok) {
      window.location.href = "/";
      return;
    }

    const payload = await response.json().catch(() => ({}));
    setError(payload.detail || "登录失败，请重试");
  } catch (error) {
    setError(`登录失败: ${error instanceof Error ? error.message : "unknown error"}`);
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = "登录";
  }
}

async function sendVerificationCode() {
  const email = normalizeEmail(registerEmailInput.value);
  if (!email) {
    setError("请先输入邮箱地址");
    setActivePanel("register");
    return;
  }

  sendCodeBtn.disabled = true;
  sendCodeBtn.textContent = "发送中...";
  setError("");

  try {
    const response = await fetch("/auth/register/send-code", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({email}),
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || "验证码发送失败");
    }
    setFeedback("验证码已发送，请查看邮箱。");
    startSendCodeCooldown(60);
  } catch (error) {
    setError(error instanceof Error ? error.message : "验证码发送失败");
    sendCodeBtn.disabled = false;
    sendCodeBtn.textContent = "发送验证码";
  }
}

async function doRegister(event) {
  event.preventDefault();
  const email = normalizeEmail(registerEmailInput.value);
  const code = verificationCodeInput.value.trim();
  const password = registerPasswordInput.value;
  const confirmPassword = registerConfirmPasswordInput.value;

  if (!email || !code || !password || !confirmPassword) {
    setError("请完整填写注册信息");
    return;
  }

  registerBtn.disabled = true;
  registerBtn.textContent = "注册中...";
  setError("");

  try {
    const response = await fetch("/auth/register", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        email,
        code,
        password,
        confirm_password: confirmPassword,
      }),
    });
    if (response.ok) {
      window.location.href = "/";
      return;
    }

    const payload = await response.json().catch(() => ({}));
    setError(payload.detail || "注册失败，请重试");
  } catch (error) {
    setError(`注册失败: ${error instanceof Error ? error.message : "unknown error"}`);
  } finally {
    registerBtn.disabled = false;
    registerBtn.textContent = "注册并进入";
  }
}

loginTabBtn.addEventListener("click", () => setActivePanel("login"));
registerTabBtn.addEventListener("click", () => setActivePanel("register"));
sendCodeBtn.addEventListener("click", sendVerificationCode);
loginForm.addEventListener("submit", doLogin);
registerForm.addEventListener("submit", doRegister);
