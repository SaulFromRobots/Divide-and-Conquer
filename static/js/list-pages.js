import { renderIcons } from './icon.js';
const listsPage = document.querySelector("#lists-page");
const listPage = document.querySelector("#list-page");
const listMessage = document.querySelector("#list-message");

function element(tag, text) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
}

function button(text, type = "button", className = "") {
    const node = element("button", text);
    node.type = type;
    node.className = className;
    return node;
}

function field(form, labelText, input, name, className = "") {
    const label = element("label", labelText);
    label.className = className;
    input.name = name;
    label.append(input);
    form.append(label);
}

function showFailure(message, response, fallback) {
    if (response.status === 401) {
        showMessage(message, "Your session expired. Please log in again.");
        const login = element("a", "Log in");
        login.href = "/login";
        message.append(" ", login);
        return;
    }
    const detail = typeof response.data === "string" && response.data.trim();
    const usableDetail = detail && !detail.startsWith("<") && response.status < 500;
    showMessage(message, usableDetail ? detail : fallback);
}

async function change(control, message, request, success, fallback, refresh) {
    control.disabled = true;
    try {
        const response = await request();
        if (!response.ok) {
            showFailure(message, response, fallback);
            return;
        }
        showMessage(message, success, false);
        await refresh(response.data);
    } finally {
        control.disabled = false;
    }
}

async function loadLists(focusId) {
    const response = await apiGet("/lists/");
    if (!response.ok) {
        showFailure(listMessage, response, "Could not load your lists. Refresh to try again.");
        return;
    }
    const userId = Number(listsPage.dataset.userId);
    const collection = document.querySelector("#lists");
    const details = await Promise.all(response.data.map(list => apiGet("/lists/" + list.ID)));
    collection.replaceChildren();
    let focus;
    response.data.forEach((list, index) => {
        const url = "/lists/" + list.ID;
        const row = element("li");
        const link = element("a", list.Name || "Untitled list");
        link.href = url + "/app";
        row.append(link);

        const form = element("form");
        const name = element("input");
        name.value = list.Name;
        name.required = true;
        field(form, "List name", name, "name", "grow");
        const rename = button("Rename", "submit");
        form.append(rename);
        form.addEventListener("submit", event => {
            event.preventDefault();
            if (!name.value.trim()) {
                showMessage(listMessage, "Enter a list name.");
                name.focus();
                return;
            }
            change(rename, listMessage, () => apiPost(url + "/rename", { name: name.value.trim() }),
                "List renamed.", "Could not rename the list.", () => loadLists(list.ID));
        });

        const detail = details[index];
        if (detail.ok && detail.data.Owners.includes(userId)) {
            const remove = button("Delete list", "button", "danger");
            remove.addEventListener("click", () => {
                if (!window.confirm("Delete this list and all its tasks?")) return;
                change(remove, listMessage, () => apiDelete(url), "List deleted.",
                    "Could not delete the list.", () => loadLists());
            });
            form.append(remove);
        }
        row.append(form);
        collection.append(row);
        if (list.ID === focusId) focus = name;
    });
    if (focus) {
        focus.focus();
        focus.select();
    }
    return response.data.length;
}

async function startListsPage() {
    const create = document.querySelector("#create-list");
    create.addEventListener("click", () => change(create, listMessage,
        () => apiPost("/lists/new"), "List created. You can rename it below.",
        "Could not create a list.", loadLists));
    const count = await loadLists();
    if (count === undefined) return;
    create.disabled = false;
    if (count === 0) {
        listMessage.textContent = "You don’t have any lists yet.";
    } else {
        listMessage.hidden = true;
    }
}

let firstStartListsPageCall = true;
async function startListPage() {
    const url = "/lists/" + listPage.dataset.listId;
    const userId = Number(listPage.dataset.userId);
    const detail = await apiGet(url);
    if (!detail.ok) {
        showFailure(listMessage, detail, "Could not open this list.");
        return;
    }
    let isOwner = detail.data.Owners.includes(userId);

    document.querySelector("#list-name").textContent = detail.data.Name || "Untitled list";
    listMessage.hidden = true;

    const taskMessage = document.querySelector("#task-message");
    const memberMessage = document.querySelector("#member-message");
    const taskList = document.querySelector("#tasks");
    const memberList = document.querySelector("#members");
    const memberForm = document.querySelector("#add-member");
    let people = null;

    function taskRow(task) {
        const row = element("li");
        const form = element("form");
        const text = element("input");
        text.value = task.Text;
        field(form, "Task", text, "text", "grow");

        if (people) {
            const assignee = element("select");
            assignee.add(new Option("Unassigned", ""));
            people.forEach(person => assignee.add(new Option(person.Name, person.ID)));
            assignee.value = task.Assignee ?? "";
            field(form, "Assignee", assignee, "assignee");
        }

        const state = element("select");
        state.add(new Option("No progress", 1));
        state.add(new Option("In progress", 2));
        state.add(new Option("Done", 3));
        state.value = task.State;
        field(form, "Status", state, "state");

        const taskUrl = url + "/items/" + task.ID;
        form.addEventListener("change", event => {
            event.preventDefault();
            change(button(""), taskMessage, () => apiPatch(taskUrl, form),
                "Task saved.", "Could not save the task.", () => loadTasks(task.ID));
        });
        if (isOwner || task.Assignee === userId) {
            const remove = button("Delete task", "button", "danger");
            remove.addEventListener("click", () => {
                if (!window.confirm("Delete this task?")) return;
                change(remove, taskMessage, () => apiDelete(taskUrl),
                    "Task deleted.", "Could not delete the task.", () => loadTasks());
            });
            form.append(remove);
        }
        row.append(form);
        return { row, text };
    }

    async function loadTasks(focusId) {
        const response = await apiGet(url + "/items");
        if (!response.ok) {
            showFailure(taskMessage, response, "Could not load tasks. Refresh to try again.");
            return;
        }
        taskList.replaceChildren();
        let focus;
        response.data.forEach(task => {
            const { row, text } = taskRow(task);
            taskList.append(row);
            if (task.ID === focusId) focus = text;
        });
        if (focus) focus.focus();
        return response.data.length;
    }

    async function loadMembers() {
        const response = await apiGet(url + "/members");
        if (!response.ok) {
            showFailure(memberMessage, response, "Could not load members. Refresh to try again.");
            return;
        }

        const { Owners, Collaborators } = response.data;
        people = [...Owners, ...Collaborators];

        memberList.replaceChildren();
        people.forEach(person => {
            const row = element("li");

            const icon = document.createElement("div");
            icon.classList.add("icon");
            icon.setAttribute("data-user", person.ID);
            icon.style.height = "16px";
            icon.style.display = "inline-block";
            row.append(icon, " ");

            const role = Owners.includes(person) ? "Owner" : "Collaborator";
            row.append(element("span", person.Name + " · " + role));

			if (isOwner) {
				let changeStanding;
				let verbs = role === "Owner" ? {name_capped: "Demote", name: "demote", endpoint: "removeOwner"} : {name_capped: "Promote", name: "promote", endpoint: "addOwner"};
				changeStanding = button(verbs.name_capped+" member", "button"); 
                changeStanding.addEventListener("click", () => {
                    if (!window.confirm(`${verbs.name_capped} ${person.Name}?`)) return;
                    change(changeStanding, memberMessage,
                        () => apiPost(url + "/members/"+verbs.endpoint, { username: person.Name }),
                        `${person.Name} ${verbs.name}d.`, `Could not ${verbs.name} the member.`, person.ID !== userId ? refreshMembersAndTasks : async () => {isOwner = (await apiGet(url)).data.Owners.includes(userId); startListPage();});
                });
                if (role !== "Owner" || Owners.length > 1) {
	                row.append(" ", changeStanding);
                }
			}

            if (isOwner && (role !== "Owner" || Owners.length > 1)) {
                const remove = button("Remove member", "button", "danger");
                remove.addEventListener("click", () => {
                    if (!window.confirm("Remove " + person.Name + " from this list?")) return;
                    change(remove, memberMessage,
                        () => apiPost(url + "/members/remove", { username: person.Name }),
                        "Member removed.", "Could not remove the member.", async () => {
                            if (person.ID === userId) {
                                window.location.assign("/app");
                                return;
                            }
                            await refreshMembersAndTasks();
                        });
                });
                row.append(" ", remove);
            }

            memberList.append(row);
        });
        renderIcons();

        return true;
    }

    async function refreshMembersAndTasks() {
        await loadMembers();
        await loadTasks();
    }


	if (firstStartListsPageCall) {
	    memberForm.addEventListener("submit", event => {
	        event.preventDefault();
	        const username = memberForm.elements.username.value.trim();
	        if (!username) {
	            showMessage(memberMessage, "Enter a username.");
	            return;
	        }
	        change(event.submitter, memberMessage,
	            () => apiPost(url + "/members/add", { username }),
	            "Member added.", "Could not add the member.", async () => {
	                memberForm.reset();
	                await refreshMembersAndTasks();
	            });
	    });

	    const addTask = document.querySelector("#add-task");
	    addTask.addEventListener("click", () => change(addTask, taskMessage,
	        () => apiPost(url + "/items/new"), "Task added. Enter its details and select Save task.",
	        "Could not add a task.", loadTasks));
	    addTask.disabled = false;
	}

    document.querySelector("#tasks-section").hidden = false;
    document.querySelector("#members-section").hidden = false;
    if (await loadMembers()) {
        memberMessage.hidden = true;
        memberForm.hidden = !isOwner;
    }
    const count = await loadTasks();
    if (count === undefined) return;
    else if (count === 0) {
        taskMessage.textContent = "This list has no tasks yet.";
    } else {
        taskMessage.hidden = true;
    }

    firstStartListsPageCall = false;
}

if (listsPage) startListsPage();
if (listPage) startListPage();
