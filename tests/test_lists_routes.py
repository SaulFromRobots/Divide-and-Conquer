"""routes/lists.py: the task routes must turn tasks into valid JSON.

The task functions in models/items.py are still stubs, so these tests swap in
fake ones with monkeypatch. Each fake returns a task the way the real function
will: State is an items.STATES member (our model contract). If Flask can't turn
a task into JSON, the GET fails, and so does the test.
"""
from flask import url_for

from models import items, lists, users


def log_in_new_user(client, username):
	password = client.post("/users/new", data={"username": username, "email": username + "@example.com"}).get_data(as_text=True)
	client.post("/user/login", data={"username": username, "password": password})


def url(app, endpoint, **values):
	# url_for builds the URL from the route's name, so this works with or
	# without the /lists prefix (CS174-18, slide 31).
	with app.test_request_context():
		return url_for(endpoint, **values)


def make_task(list_id, task_id, state, assignee=None):
	return {"ID": task_id, "ListID": list_id, "Text": "Milk", "Assignee": assignee,
		"State": state, "OrderPlacement": task_id}


def alice_and_her_list(app, client):
	log_in_new_user(client, "alice")
	with app.app_context():
		alice = users.user_id_of_name("alice")
		list_id = lists.list_create(alice, "Groceries")
	return alice, list_id


def test_get_one_task_gives_valid_json(app, client, monkeypatch):
	alice, list_id = alice_and_her_list(app, client)
	task = make_task(list_id, 1, items.STATES.InProgress, alice)
	monkeypatch.setattr(items, "item_get", lambda list_id, item_id: task)

	response = client.get(url(app, "lists.lists_id_items_id", list_id=list_id, item_id=1))

	assert response.status_code == 200
	# State goes out as a number, the same way the client sends it.
	assert response.get_json() == {"ID": 1, "ListID": list_id, "Text": "Milk",
		"Assignee": alice, "State": 2, "OrderPlacement": 1}


def test_get_all_tasks_gives_valid_json(app, client, monkeypatch):
	alice, list_id = alice_and_her_list(app, client)
	tasks = [make_task(list_id, 1, items.STATES.NoProgress),
		make_task(list_id, 2, items.STATES.Done, alice)]
	monkeypatch.setattr(items, "items_of_list", lambda list_id: tasks)

	response = client.get(url(app, "lists.lists_id_items", list_id=list_id))

	assert response.status_code == 200
	assert [task["State"] for task in response.get_json()] == [1, 3]
