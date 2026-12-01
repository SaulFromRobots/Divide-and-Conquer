//change color and log out
const accountMessage = document.getElementById("message");
const colorForm = document.getElementById("color-form");

colorForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const result = await apiPost("/user/changeColor", colorForm);

  if (result.ok) {
    showMessage(accountMessage, "Color saved.", false);
  } else if (result.status === 401) {
    window.location.href = "/login";
  } else {
    showMessage(accountMessage, result.data);
  }
});

document.getElementById("logout").addEventListener("click", async () => {
  await apiPost("/user/logOut");
  window.location.href = "/login";
});

import { renderIcons } from './icon.js';
renderIcons();
