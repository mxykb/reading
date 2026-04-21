const form = document.getElementById("login-form");
const passwordInput = document.getElementById("password");
const errorBox = document.getElementById("error");
const loginBtn = document.getElementById("login-btn");

async function doLogin(event) {
  event.preventDefault();
  const password = passwordInput.value;
  if (!password) {
    errorBox.textContent = "请输入密码";
    return;
  }

  loginBtn.disabled = true;
  loginBtn.textContent = "登录中...";
  errorBox.textContent = "";

  try {
    const response = await fetch("/auth/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ password }),
    });

    if (response.ok) {
      window.location.href = "/";
      return;
    }

    const payload = await response.json().catch(() => ({}));
    errorBox.textContent = payload.detail || "登录失败，请重试";
  } catch (error) {
    errorBox.textContent = `登录失败: ${error instanceof Error ? error.message : "unknown error"}`;
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = "登录";
  }
}

form.addEventListener("submit", doLogin);
