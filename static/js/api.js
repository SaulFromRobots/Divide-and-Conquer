//api.js: the place where every page talks to our api
//our routes read form fields, so we send URLsearchparams, not json
//every function returns {ok, status, data}

async function readResponse(response) {
  const type = response.headers.get("Content-Type") || "";
  const data = type.includes("application/json")
    ? await response.json()
    : await response.text();
  return { ok: response.ok, status: response.status, data: data };
}

//fields is an object like {username: } or a <form> element
async function apiSend(method, url, fields = {}) {
  const body =
    fields instanceof HTMLFormElement
      ? new URLSearchParams(new FormData(fields))
      : new URLSearchParams(fields);
  try {
    const response = await fetch(url, {
      method: method,
      body: body,
      credentials: "same-origin",
    });
    return await readResponse(response);
  } catch (error) {
    return {
      ok: false,
      status: 0,
      data: "Can't reach the server. Is it running?",
    };
  }
}

function apiPost(url, fields) {
  return apiSend("POST", url, fields);
}
function apiPatch(url, fields) {
  return apiSend("PATCH", url, fields);
}

async function apiGet(url) {
  try {
    const response = await fetch(url, { credentials: "same-origin" });
    return await readResponse(response);
  } catch (error) {
    return {
      ok: false,
      status: 0,
      data: "Can't reach the server. Is it running?",
    };
  }
}

async function apiDelete(url) {
  try {
    const response = await fetch(url, {
      method: "DELETE",
      credentials: "same-origin",
    });
    return await readResponse(response);
  } catch (error) {
    return {
      ok: false,
      status: 0,
      data: "Can't reach the server. Is it running?",
    };
  }
}

//show a message on the page. textContent, never innerHTML, so text
//the user typed can't run as HTML
function showMessage(element, text, isError = true) {
  element.textContent = text;
  element.className = isError ? "message error" : "message success";
  element.hidden = false;
}
