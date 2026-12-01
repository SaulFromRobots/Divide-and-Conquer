"""The /lists routes: good input, bad input, and the wrong user.
"""
import pytest

MISSING = 9999  # a list ID that doesn't exist


def sign_up_and_log_in(client, username):
	password = client.post("/users/new", data={"username": username, "email": username + "@example.com"}).get_data(as_text=True)
	client.post("/user/login", data={"username": username, "password": password})


@pytest.fixture
def alice(app):
	client = app.test_client()
	sign_up_and_log_in(client, "alice")
	return client


@pytest.fixture
def bob(app):
	client = app.test_client()
	sign_up_and_log_in(client, "bob")
	return client


@pytest.fixture
def alices_list(alice):
	"""alice creates a list and returns its ID."""
	return alice.post("/lists/new").get_json()


# GET /lists/ : my lists

def test_my_lists_starts_empty(alice):
	response = alice.get("/lists/")
	assert response.status_code == 200
	assert response.get_json() == []


def test_my_lists_shows_my_new_list(alice, alices_list):
	assert alice.get("/lists/").get_json() == [{"ID": alices_list, "Name": "New list"}]


def test_my_lists_hides_other_peoples_lists(bob, alices_list):
	assert bob.get("/lists/").get_json() == []


def test_my_lists_needs_a_login(client):
	assert client.get("/lists/").status_code == 401
 
# POST /lists/new : create a list

def test_new_list_makes_me_the_owner(alice, alices_list):
	the_list = alice.get(f"/lists/{alices_list}").get_json()
	assert the_list["Name"] == "New list"
	assert len(the_list["Owners"]) == 1
	assert the_list["Collaborators"] == []


def test_new_list_needs_a_login(client):
	assert client.post("/lists/new").status_code == 401


# GET /lists/<id> : one list

def test_get_a_list_i_am_in(alice, alices_list):
	response = alice.get(f"/lists/{alices_list}")
	assert response.status_code == 200
	assert response.get_json()["ID"] == alices_list


def test_get_a_missing_list(alice):
	assert alice.get(f"/lists/{MISSING}").status_code == 404


def test_get_someone_elses_list(bob, alices_list):
	assert bob.get(f"/lists/{alices_list}").status_code == 403


def test_get_a_list_needs_a_login(client, alices_list):
	assert client.get(f"/lists/{alices_list}").status_code == 401
 
# POST /lists/<id>/rename

def test_rename_my_list(alice, alices_list):
	response = alice.post(f"/lists/{alices_list}/rename", data={"name": "Groceries"})
	assert response.status_code == 200
	assert alice.get(f"/lists/{alices_list}").get_json()["Name"] == "Groceries"


def test_rename_without_a_name(alice, alices_list):
	assert alice.post(f"/lists/{alices_list}/rename", data={}).status_code == 400


def test_rename_a_missing_list(alice):
	assert alice.post(f"/lists/{MISSING}/rename", data={"name": "X"}).status_code == 404


def test_rename_someone_elses_list(alice, bob, alices_list):
	assert bob.post(f"/lists/{alices_list}/rename", data={"name": "Mine now"}).status_code == 403
	# The name didn't change.
	assert alice.get(f"/lists/{alices_list}").get_json()["Name"] == "New list"


def test_rename_needs_a_login(client, alices_list):
	assert client.post(f"/lists/{alices_list}/rename", data={"name": "X"}).status_code == 401
# DELETE /lists/<id>

def test_delete_my_list(alice, alices_list):
	assert alice.delete(f"/lists/{alices_list}").status_code == 200
	assert alice.get(f"/lists/{alices_list}").status_code == 404


def test_delete_a_missing_list(alice):
	assert alice.delete(f"/lists/{MISSING}").status_code == 404


def test_delete_someone_elses_list(alice, bob, alices_list):
	assert bob.delete(f"/lists/{alices_list}").status_code == 403
	assert alice.get(f"/lists/{alices_list}").status_code == 200  # still there


def test_a_collaborator_cannot_delete(bob, alices_list, query):
	# Make bob a collaborator directly in the database. Role 2 is 'Colab'.
	query("INSERT INTO ListMembers (ListID, UserID, Role) SELECT %s, ID, 2 FROM Users WHERE Name = 'bob'", (alices_list,))
	assert bob.get(f"/lists/{alices_list}").status_code == 200  # bob can see it
	assert bob.delete(f"/lists/{alices_list}").status_code == 403  # but not delete it


def test_delete_needs_a_login(client, alices_list):
	assert client.delete(f"/lists/{alices_list}").status_code == 401