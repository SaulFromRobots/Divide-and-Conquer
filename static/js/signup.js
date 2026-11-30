//signup: creates the account
const signupForm = document.getElementById("signup-form");
const signupMessage = document.getElementById("message");
const newPassword = document.getElementById("new-password");
const passwordText = document.getElementById("password-text");

signupForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const button = signupForm.querySelector("button");
  button.disabled = true;
  const result = await apiPost("/users/new", signupForm);
  button.disabled = false;

  if (result.ok) {
    //new password as plain text
    passwordText.textContent = result.data;
    signupForm.hidden = true;
    signupMessage.hidden = true;
    document.getElementById("login-link").hidden = true;
    newPassword.hidden = false;
  } else {
    showMessage(signupMessage, result.data);
  }
});
document.getElementById("copy-password").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(passwordText.textContent);
    showMessage(signupMessage, "Password copied.", false);
  } catch (error) {
    showMessage(
      signupMessage,
      "Couldn't copy. Select the password and copy it yourself.",
    );
  }
});
