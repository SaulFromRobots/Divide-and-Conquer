"""models/members.py: member queries on dac_test (Phase 3).

Each test calls a model function inside an app context, because get_db()
needs the app. The helpers add rows directly with the query fixture.
"""
from models import members
from models.members import ROLES


def add_user(query, name):
	query("INSERT INTO Users (Name, Email, HashedPass, Color) VALUES (%s, %s, %s, %s)",
		(name, name + "@example.com", "x", "000000"))
	return query("SELECT ID FROM Users WHERE Name = %s", (name,))[0][0]


def add_list(query, name="Groceries"):
	query("INSERT INTO Lists (Name) VALUES (%s)", (name,))
	return query("SELECT MAX(ID) FROM Lists")[0][0]


def add_member(query, list_id, user_id, role="Colab"):
	query("INSERT INTO ListMembers (ListID, UserID, Role) VALUES (%s, %s, %s)",
		(list_id, user_id, role))


def test_member_role_of_an_owner_and_a_collaborator(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	with app.app_context():
		assert members.member_role(list_id, henry) == ROLES.Owner
		assert members.member_role(list_id, saul) == ROLES.Colab


def test_member_role_of_a_user_who_is_not_a_member_is_none(app, query):
	henry = add_user(query, "Henry")
	outsider = add_user(query, "Outsider")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	with app.app_context():
		assert members.member_role(list_id, outsider) is None


def test_member_role_on_another_list_is_none(app, query):
	# Being on one list must not open another list (CS174-22, slide 7).
	henry = add_user(query, "Henry")
	groceries = add_list(query, "Groceries")
	secret = add_list(query, "Someone else's list")
	add_member(query, groceries, henry, "Owner")
	with app.app_context():
		assert members.member_role(secret, henry) is None


def test_member_role_of_a_missing_list_is_none(app, query):
	henry = add_user(query, "Henry")
	with app.app_context():
		assert members.member_role(999, henry) is None
