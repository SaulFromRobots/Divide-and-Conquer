"""The whole demo, start to finish, the way we'll show it in class.
"""
DONE = 3  # items.STATES.Done, sent and received as its number


def sign_up(client, username):
	response = client.post("/users/new", data={"username": username, "email": username + "@example.com"})
	assert response.status_code == 200
	return response.get_data(as_text=True)  # the generated password


def log_in(client, username, password):
	response = client.post("/user/login", data={"username": username, "password": password})
	assert response.status_code == 302


def test_the_demo_flow(app):
	alice = app.test_client()
	bob = app.test_client()

	# 1. Both sign up, and alice logs in.
	alice_password = sign_up(alice, "alice")
	bob_password = sign_up(bob, "bob")
	log_in(alice, "alice", alice_password)
	assert alice.get("/app").status_code == 200

	# 2. alice creates a list and names it.
	list_id = alice.post("/lists/new").get_json()
	assert alice.post(f"/lists/{list_id}/rename", data={"name": "CS 174 project"}).status_code == 200

	# 3. alice shares it with bob.
	assert alice.post(f"/lists/{list_id}/members/add", data={"username": "bob"}).status_code == 200
	members = alice.get(f"/lists/{list_id}/members").get_json()
	bob_id = members["Collaborators"][0]["ID"]

	# 4. alice adds a task, writes it, and assigns it to bob.
	task_id = alice.post(f"/lists/{list_id}/items/new").get_json()
	task_url = f"/lists/{list_id}/items/{task_id}"
	assert alice.patch(task_url, data={"text": "Write the README", "assignee": bob_id}).status_code == 200

	# 5. bob logs in and finds the shared list and his task.
	log_in(bob, "bob", bob_password)
	assert bob.get("/lists/").get_json() == [{"ID": list_id, "Name": "CS 174 project"}]
	assert bob.get(f"/lists/{list_id}/app").status_code == 200
	task = bob.get(task_url).get_json()
	assert task["Text"] == "Write the README"
	assert task["Assignee"] == bob_id

	# 6. bob marks it done, and alice sees that.
	assert bob.patch(task_url, data={"state": DONE}).status_code == 200
	task = alice.get(task_url).get_json()
	assert task["State"] == DONE
	assert task["Text"] == "Write the README"  # unchanged
	assert task["Assignee"] == bob_id  # unchanged

	# 7. bob, the assignee, removes the finished task.
	assert bob.delete(task_url).status_code == 200
	assert alice.get(f"/lists/{list_id}/items").get_json() == []

	# 8. Both log out, and the API stops answering them.
	for client in (alice, bob):
		assert client.post("/user/logOut").status_code == 200
		assert client.get("/lists/").status_code == 401