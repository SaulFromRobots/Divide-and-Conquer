"""The account routes: change your username, change your password, and delete your account.

Each test signs up and logs in through the real routes, like the browser does.
The query fixture checks what the database saved.
"""
import pytest

from models import users


def sign_up(client, name):
	"""Sign up through the API, and return the random password it makes."""
	return client.post("/users/new", data={"username": name,
		"email": name + "@example.com"}).get_data(as_text=True)


def log_in(client, name, password):
	return client.post("/user/login", data={"username": name, "password": password})


def new_user(app, name):
	"""A new browser (test client) that signed up and logged in. Returns it and the password."""
	client = app.test_client()
	password = sign_up(client, name)
	log_in(client, name, password)
	return client, password


def make_list(client, name):
	"""Make a list through the API, rename it, and return its ID."""
	list_id = client.post("/lists/new").get_json()
	client.post(f"/lists/{list_id}/rename", data={"name": name})
	return list_id


def user_id(query, name):
	return query("SELECT ID FROM Users WHERE Name = %s", (name,))[0][0]


# POST /user/changeUsername

def test_change_username(app, query):
	alice, password = new_user(app, "alice")
	response = alice.post("/user/changeUsername", data={"username": "alicia"})
	assert response.status_code == 200
	assert response.get_data(as_text=True) == "alicia"
	assert query("SELECT Name FROM Users") == [("alicia",)]
	# The new name logs in, and the old one doesn't.
	assert log_in(app.test_client(), "alicia", password).status_code == 302
	assert log_in(app.test_client(), "alice", password).status_code == 401


def test_change_username_to_a_taken_name_in_any_case(app, query):
	# Names ignore case (design question 1), so "SAUL" is taken by "saul".
	new_user(app, "saul")
	alice, _ = new_user(app, "alice")
	response = alice.post("/user/changeUsername", data={"username": "SAUL"})
	assert response.status_code == 400
	assert response.get_data(as_text=True) == "Username already in use"
	assert query("SELECT Name FROM Users ORDER BY ID") == [("saul",), ("alice",)]


def test_change_only_the_case_of_your_own_name(app, query):
	alice, _ = new_user(app, "alice")
	assert alice.post("/user/changeUsername", data={"username": "Alice"}).status_code == 200
	assert query("SELECT Name FROM Users") == [("Alice",)]


@pytest.mark.parametrize("bad_name", ["", "   ", "x" * 257])
def test_change_username_refuses_an_empty_or_too_long_name(app, query, bad_name):
	alice, _ = new_user(app, "alice")
	assert alice.post("/user/changeUsername", data={"username": bad_name}).status_code == 400
	assert query("SELECT Name FROM Users") == [("alice",)]


def test_a_256_character_username_fits(app, query):
	alice, _ = new_user(app, "alice")
	assert alice.post("/user/changeUsername", data={"username": "x" * 256}).status_code == 200
	assert query("SELECT CHAR_LENGTH(Name) FROM Users") == [(256,)]


# POST /user/changePassword

def test_change_password(app):
	alice, old = new_user(app, "alice")
	response = alice.post("/user/changePassword", data={"password": old, "newPassword": "a-new-password"})
	assert response.status_code == 200
	assert log_in(app.test_client(), "alice", "a-new-password").status_code == 302
	assert log_in(app.test_client(), "alice", old).status_code == 401


def test_change_password_logs_out_only_the_other_sessions(app):
	alice, old = new_user(app, "alice")
	laptop = app.test_client()
	log_in(laptop, "alice", old)
	assert laptop.get("/lists/").status_code == 200
	alice.post("/user/changePassword", data={"password": old, "newPassword": "a-new-password"})
	# The other session ended, and this one still works.
	assert laptop.get("/lists/").status_code == 401
	assert alice.get("/lists/").status_code == 200


def test_change_password_needs_the_current_password(app, query):
	alice, _ = new_user(app, "alice")
	before = query("SELECT HashedPass FROM Users")
	response = alice.post("/user/changePassword", data={"password": "wrong", "newPassword": "a-new-password"})
	assert response.status_code == 403
	assert query("SELECT HashedPass FROM Users") == before


def test_change_password_refuses_a_short_new_password(app, query):
	alice, old = new_user(app, "alice")
	before = query("SELECT HashedPass FROM Users")
	response = alice.post("/user/changePassword", data={"password": old, "newPassword": "short"})
	assert response.status_code == 400
	assert query("SELECT HashedPass FROM Users") == before


# DELETE /users/self

def test_delete_your_account(app, query):
	alice, password = new_user(app, "alice")
	response = alice.delete("/users/self")
	assert response.status_code == 200
	assert any(cookie.startswith("token=;") for cookie in response.headers.getlist("Set-Cookie"))
	assert query("SELECT COUNT(*) FROM Users") == [(0,)]
	assert query("SELECT COUNT(*) FROM Sessions") == [(0,)]
	assert log_in(app.test_client(), "alice", password).status_code == 401


def test_delete_also_deletes_the_lists_where_you_are_alone(app, query):
	alice, _ = new_user(app, "alice")
	list_id = make_list(alice, "Mine")
	alice.post(f"/lists/{list_id}/items/new")
	assert alice.delete("/users/self").status_code == 200
	assert query("SELECT COUNT(*) FROM Lists") == [(0,)]
	assert query("SELECT COUNT(*) FROM Items") == [(0,)]


def test_delete_leaves_shared_lists_and_unassigns_your_tasks(app, query):
	# Alice owns Groceries. Bob is a collaborator, and a task is assigned to him.
	alice, _ = new_user(app, "alice")
	bob, _ = new_user(app, "bob")
	list_id = make_list(alice, "Groceries")
	alice.post(f"/lists/{list_id}/members/add", data={"username": "bob"})
	task_id = alice.post(f"/lists/{list_id}/items/new").get_json()
	alice.patch(f"/lists/{list_id}/items/{task_id}", data={"assignee": str(user_id(query, "bob"))})
	assert bob.delete("/users/self").status_code == 200
	# The list and the task stay. Bob is gone, and the task has no assignee now.
	assert query("SELECT Name FROM Lists") == [("Groceries",)]
	assert query(
		"SELECT Users.Name FROM ListMembers JOIN Users ON Users.ID = ListMembers.UserID") == [("alice",)]
	assert query("SELECT Assignee FROM Items WHERE ID = %s", (task_id,)) == [(None,)]


def test_an_owner_can_delete_the_account_when_another_owner_stays(app, query):
	alice, _ = new_user(app, "alice")
	new_user(app, "bob")
	list_id = make_list(alice, "Team project")
	alice.post(f"/lists/{list_id}/members/addOwner", data={"username": "bob"})
	assert alice.delete("/users/self").status_code == 200
	assert query(
		"SELECT Users.Name, ListMembers.Role FROM ListMembers"
		" JOIN Users ON Users.ID = ListMembers.UserID") == [("bob", "Owner")]


def test_the_last_owner_of_a_shared_list_cannot_delete_the_account(app, query):
	# Alice also has a list of her own. Because the delete is refused, that list
	# must stay too: nothing changes at all.
	alice, _ = new_user(app, "alice")
	new_user(app, "bob")
	make_list(alice, "Mine")
	shared = make_list(alice, "Groceries")
	alice.post(f"/lists/{shared}/members/add", data={"username": "bob"})
	response = alice.delete("/users/self")
	assert response.status_code == 400
	assert "Groceries" in response.get_data(as_text=True)
	assert query("SELECT Name FROM Lists ORDER BY ID") == [("Mine",), ("Groceries",)]
	assert query("SELECT COUNT(*) FROM Users") == [(2,)]
	# Alice is still logged in.
	assert alice.get("/lists/").status_code == 200


class FailOnDeleteUser:
	"""Wraps this request's connection, so the last DELETE (the user's row) fails on purpose."""

	def __init__(self, real):
		self.real = real

	def cursor(self, **options):
		return FailingCursor(self.real.cursor(**options))

	def __getattr__(self, name):
		return getattr(self.real, name)


class FailingCursor:
	def __init__(self, real):
		self.real = real

	def execute(self, sql, params=()):
		if sql.startswith("DELETE FROM Users"):
			raise RuntimeError("DELETE FROM Users failed on purpose")
		return self.real.execute(sql, params)

	def __getattr__(self, name):
		return getattr(self.real, name)


def test_a_failed_delete_changes_nothing(app, query, monkeypatch):
	# Alice has a list of her own and is a collaborator in Bob's list. The
	# DELETEs of her list and her memberships run, then the last DELETE fails.
	# The rollback must undo the earlier DELETEs too (CS174-11, slide 41).
	alice, _ = new_user(app, "alice")
	bob, _ = new_user(app, "bob")
	make_list(alice, "Mine")
	shared = make_list(bob, "Groceries")
	bob.post(f"/lists/{shared}/members/add", data={"username": "alice"})
	alice_id = user_id(query, "alice")
	with app.app_context():
		real = users.get_db()
		monkeypatch.setattr(users, "get_db", lambda: FailOnDeleteUser(real))
		with pytest.raises(RuntimeError):
			users.user_delete(alice_id)
		# Without a rollback, this commit would save the earlier DELETEs.
		real.commit()
	assert query("SELECT Name FROM Lists ORDER BY ID") == [("Mine",), ("Groceries",)]
	assert query("SELECT COUNT(*) FROM ListMembers WHERE UserID = %s", (alice_id,)) == [(2,)]
	assert query("SELECT COUNT(*) FROM Users") == [(2,)]


# All three need a login.

@pytest.mark.parametrize("method, url, data", [
	("post", "/user/changeUsername", {"username": "someone"}),
	("post", "/user/changePassword", {"password": "x", "newPassword": "a-new-password"}),
	("delete", "/users/self", {}),
])
def test_these_routes_need_a_login(client, method, url, data):
	assert getattr(client, method)(url, data=data).status_code == 401
