//login.js. sends the login form with fetch(), and shows errors on the page
const loginForm = document.getElementById("login-form");
const loginMessage = document.getElementById("message");

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault(); //stay on the page in order to see the errors

  const button = loginForm.querySelector("button");
  button.disabled = true; //stop double clicks
  const result = await apiPost("/user/login", loginForm);
  button.disabled = false;

  if (result.ok) {
    window.location.href = "/app"; //logged in -> my lists
  } else {
    showMessage(loginMessage, result.data); //bad username&password
    loginForm.password.value = "";
    loginForm.password.focus();
  }
});
