import { renderIcons } from "./icon.js";
let deleteLock = true;
const accountMessage = document.getElementById("message");

[...document.querySelectorAll("form")].map((formElement) => {
  formElement.addEventListener("submit", async (event) => {
    event.preventDefault();
    deleteLock = true;

    let infoName = ((s) => s.charAt(0).toUpperCase() + s.slice(1))(
      event.target.id.replace(/-form$/, ""),
    );

    const result = await apiPost("/user/change" + infoName, formElement);

    if (result.ok) {
      showMessage(accountMessage, infoName + " saved.", false);
      renderIcons();
    } else if (result.status === 401) {
      window.location.href = "/login";
    } else {
      showMessage(accountMessage, result.data);
    }
  });
});

document.getElementById("logout").addEventListener("click", async () => {
  await apiPost("/user/logOut");
  window.location.href = "/login";
});

document.getElementById("delete").addEventListener("click", async () => {
  if (deleteLock) {
    showMessage(
      accountMessage,
      "Are you sure? If you press 'delete' again then your account will be gone forever.",
    );
    deleteLock = false;
  } else {
    apiDelete("/users/self").then((r) => {
      if (r.ok || r.status === 401) {
        window.location.href = "/login";
      } else {
        showMessage(accountMessage, r.data);
      }
    });
  }
});

apiGet("/users/self").then((e) => {
  document.querySelector("#color").value = "#" + e.data.Color;
  document.querySelector("#username").value = e.data.Name;
});

renderIcons();
