"""The /lists/<id>/members routes: good input, bad input, and the wrong user.
"""
import pytest

from tests.test_lists_api import MISSING, alice, alices_list, bob, sign_up_and_log_in  # noqa: F401


@pytest.fixture
def carol(app):
	client = app.test_client()
	sign_up_and_log_in(client, "carol")
	return client


@pytest.fixture
def bob_joins(alice, bob, alices_list):
	"""alice adds bob to her list as a collaborator."""
	alice.post(f"/lists/{alices_list}/members/add", data={"username": "bob"})


def names(people):
	return [person["Name"] for person in people]


# GET /lists/<id>/members

def test_a_new_list_has_only_its_owner(alice, alices_list):
	response = alice.get(f"/lists/{alices_list}/members")
	assert response.status_code == 200
	assert names(response.get_json()["Owners"]) == ["alice"]
	assert response.get_json()["Collaborators"] == []


def test_members_of_a_missing_list(alice):
	assert alice.get(f"/lists/{MISSING}/members").status_code == 404


def test_members_are_hidden_from_non_members(bob, alices_list):
	assert bob.get(f"/lists/{alices_list}/members").status_code == 403


def test_members_need_a_login(client, alices_list):
	assert client.get(f"/lists/{alices_list}/members").status_code == 401


# POST /lists/<id>/members/add

def test_owner_adds_a_collaborator(alice, bob, alices_list):
	response = alice.post(f"/lists/{alices_list}/members/add", data={"username": "bob"})
	assert response.status_code == 200
	assert names(alice.get(f"/lists/{alices_list}/members").get_json()["Collaborators"]) == ["bob"]
	assert bob.get(f"/lists/{alices_list}").status_code == 200  # bob can open it now


def test_add_an_unknown_user(alice, alices_list):
	assert alice.post(f"/lists/{alices_list}/members/add", data={"username": "nobody"}).status_code == 404


def test_add_someone_twice(alice, alices_list, bob_joins):
	assert alice.post(f"/lists/{alices_list}/members/add", data={"username": "bob"}).status_code == 400


def test_add_without_a_username(alice, alices_list):
	assert alice.post(f"/lists/{alices_list}/members/add", data={}).status_code == 400


def test_a_stranger_cannot_add_themselves(bob, alices_list):
	assert bob.post(f"/lists/{alices_list}/members/add", data={"username": "bob"}).status_code == 403


def test_a_collaborator_cannot_add(bob, carol, alices_list, bob_joins):
	assert bob.post(f"/lists/{alices_list}/members/add", data={"username": "carol"}).status_code == 403


def test_add_needs_a_login(client, alices_list):
	assert client.post(f"/lists/{alices_list}/members/add", data={"username": "bob"}).status_code == 401
# POST /lists/<id>/members/remove

def test_owner_removes_a_collaborator(alice, bob, alices_list, bob_joins):
	assert alice.post(f"/lists/{alices_list}/members/remove", data={"username": "bob"}).status_code == 200
	assert bob.get(f"/lists/{alices_list}").status_code == 403  # bob lost access


def test_remove_someone_who_is_not_a_member(alice, bob, alices_list):
	assert alice.post(f"/lists/{alices_list}/members/remove", data={"username": "bob"}).status_code == 400


def test_the_last_owner_cannot_be_removed(alice, alices_list):
	assert alice.post(f"/lists/{alices_list}/members/remove", data={"username": "alice"}).status_code == 400
	assert alice.get(f"/lists/{alices_list}").status_code == 200  # alice is still in


def test_a_collaborator_cannot_remove(alice, bob, alices_list, bob_joins):
	assert bob.post(f"/lists/{alices_list}/members/remove", data={"username": "alice"}).status_code == 403


# POST /lists/<id>/members/addOwner and /removeOwner

def test_owner_promotes_a_collaborator(alice, alices_list, bob_joins):
	assert alice.post(f"/lists/{alices_list}/members/addOwner", data={"username": "bob"}).status_code == 200
	members = alice.get(f"/lists/{alices_list}/members").get_json()
	assert names(members["Owners"]) == ["alice", "bob"]
	assert members["Collaborators"] == []


def test_the_last_owner_cannot_step_down(alice, alices_list):
	assert alice.post(f"/lists/{alices_list}/members/removeOwner", data={"username": "alice"}).status_code == 400


def test_a_collaborator_cannot_promote_themselves(bob, alices_list, bob_joins):
	assert bob.post(f"/lists/{alices_list}/members/addOwner", data={"username": "bob"}).status_code == 403