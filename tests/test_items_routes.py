"""The task routes with the real models/items.py, end to end.

tests/test_lists_routes.py swaps in fake task functions with monkeypatch.
These tests use the real ones, the way the list page will: sign up, log in,
make a list, then add, change, read, and delete a task.
"""
from flask import url_for


def log_in_new_user(client, username):
	password = client.post("/users/new", data={"username": username,
		"email": username + "@example.com"}).get_data(as_text=True)
	client.post("/user/login", data={"username": username, "password": password})


def url(app, endpoint, **values):
	# url_for builds the URL from the route's name (CS174-18, slide 31).
	with app.test_request_context():
		return url_for(endpoint, **values)


def new_list(app, client):
	"""Make a list through the API. Returns its ID and its owner's ID."""
	list_id = client.post(url(app, "lists.lists_new")).get_json()
	owner = client.get(url(app, "lists.lists_id", list_id=list_id)).get_json()["Owners"][0]
	return list_id, owner


def test_a_task_from_new_to_deleted(app, client):
	log_in_new_user(client, "alice")
	list_id, alice = new_list(app, client)
	task_id = client.post(url(app, "lists.lists_id_items_new", list_id=list_id)).get_json()
	task_url = url(app, "lists.lists_id_items_id", list_id=list_id, item_id=task_id)

	# Change all three values. The client sends State as a number.
	response = client.patch(task_url, data={"text": "Milk", "assignee": str(alice), "state": "2"})
	assert response.status_code == 200
	assert client.get(url(app, "lists.lists_id_items", list_id=list_id)).get_json() == [
		{"ID": task_id, "ListID": list_id, "Text": "Milk", "Assignee": alice,
			"State": 2, "OrderPlacement": 1},
	]

	# Send only the state: the route keeps the text and the assignee that it
	# read with item_get.
	assert client.patch(task_url, data={"state": "3"}).status_code == 200
	task = client.get(task_url).get_json()
	assert (task["Text"], task["Assignee"], task["State"]) == ("Milk", alice, 3)

	assert client.delete(task_url).status_code == 200
	assert client.get(task_url).status_code == 404
	assert client.get(url(app, "lists.lists_id_items", list_id=list_id)).get_json() == []


def test_another_lists_url_cannot_reach_the_task(app):
	# Bob is a member of his own list, so the route lets him in. But the task
	# is in Alice's list, so the ListID check in items.py finds nothing, and
	# Alice's task doesn't change (CS174-22, slide 7).
	alice_client = app.test_client()
	bob_client = app.test_client()
	log_in_new_user(alice_client, "alice")
	log_in_new_user(bob_client, "bob")
	alices_list, _ = new_list(app, alice_client)
	bobs_list, _ = new_list(app, bob_client)
	task_id = alice_client.post(url(app, "lists.lists_id_items_new", list_id=alices_list)).get_json()
	alices_url = url(app, "lists.lists_id_items_id", list_id=alices_list, item_id=task_id)
	alice_client.patch(alices_url, data={"text": "Alice's task"})

	wrong_url = url(app, "lists.lists_id_items_id", list_id=bobs_list, item_id=task_id)
	assert bob_client.get(wrong_url).status_code == 404
	assert bob_client.patch(wrong_url, data={"text": "Hacked"}).status_code == 404
	assert bob_client.delete(wrong_url).status_code == 404

	assert alice_client.get(alices_url).get_json()["Text"] == "Alice's task"
