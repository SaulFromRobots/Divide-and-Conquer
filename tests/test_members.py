"""models/members.py: member queries on dac_test (Phase 3).

Each test calls a model function inside an app context, because get_db()
needs the app. The helpers add rows directly with the query fixture.
"""
import pytest

from models import members
from models.members import ROLES


def add_user(query, name, color="000000"):
	query("INSERT INTO Users (Name, Email, HashedPass, Color) VALUES (%s, %s, %s, %s)",
		(name, name + "@example.com", "x", color))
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


def test_members_of_list_groups_people_by_role(app, query):
	# Henry is under Owners only, not under Collaborators too (team decision,
	# Nov 28). Each group is sorted by ID, not by name.
	henry = add_user(query, "Henry", "1f77b4")
	saul = add_user(query, "Saul", "ff7f0e")
	beezy = add_user(query, "Beezy", "2ca02c")
	list_id = add_list(query)
	add_member(query, list_id, beezy, "Colab")
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	with app.app_context():
		assert members.members_of_list(list_id) == {
			"Owners": [{"ID": henry, "Name": "Henry", "Color": "1f77b4"}],
			"Collaborators": [
				{"ID": saul, "Name": "Saul", "Color": "ff7f0e"},
				{"ID": beezy, "Name": "Beezy", "Color": "2ca02c"},
			],
		}


def test_members_of_list_shows_only_that_list(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	groceries = add_list(query, "Groceries")
	homework = add_list(query, "Homework")
	add_member(query, groceries, henry, "Owner")
	add_member(query, homework, saul, "Owner")
	with app.app_context():
		result = members.members_of_list(groceries)
		assert [user["ID"] for user in result["Owners"]] == [henry]
		assert result["Collaborators"] == []


def test_members_of_an_empty_or_missing_list(app, query):
	list_id = add_list(query)
	with app.app_context():
		assert members.members_of_list(list_id) == {"Owners": [], "Collaborators": []}
		assert members.members_of_list(999) == {"Owners": [], "Collaborators": []}


def test_member_add_adds_a_collaborator(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	with app.app_context():
		assert members.member_add(list_id, "Saul") == "added"
	# A new connection still sees the row, so member_add committed it.
	assert query("SELECT UserID, Role FROM ListMembers WHERE ListID = %s ORDER BY UserID",
		(list_id,)) == [(henry, "Owner"), (saul, "Colab")]


def test_member_add_can_add_an_owner(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	with app.app_context():
		assert members.member_add(list_id, "Saul", ROLES.Owner) == "added"
		assert members.member_role(list_id, saul) == ROLES.Owner


def test_member_add_ignores_case_in_the_name(app, query):
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	with app.app_context():
		assert members.member_add(list_id, "SAUL") == "added"
		assert members.member_role(list_id, saul) == ROLES.Colab


def test_member_add_of_an_unknown_name(app, query):
	list_id = add_list(query)
	with app.app_context():
		assert members.member_add(list_id, "nobody") == "no_such_user"
	assert query("SELECT COUNT(*) FROM ListMembers")[0][0] == 0


def test_member_add_twice_is_already_member(app, query):
	saul = add_user(query, "Saul")
	beezy = add_user(query, "Beezy")
	list_id = add_list(query)
	add_member(query, list_id, saul, "Colab")
	with app.app_context():
		# The second add doesn't change Saul's role.
		assert members.member_add(list_id, "Saul", ROLES.Owner) == "already_member"
		# The same connection still works after the refused INSERT.
		assert members.member_add(list_id, "Beezy") == "added"
	assert query("SELECT UserID, Role FROM ListMembers WHERE ListID = %s ORDER BY UserID",
		(list_id,)) == [(saul, "Colab"), (beezy, "Colab")]


def test_member_set_role_promotes_a_collaborator(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	groceries = add_list(query, "Groceries")
	homework = add_list(query, "Homework")
	add_member(query, groceries, henry, "Owner")
	add_member(query, groceries, saul, "Colab")
	add_member(query, homework, saul, "Colab")
	with app.app_context():
		assert members.member_set_role(groceries, "Saul", ROLES.Owner) == "changed"
	# Committed, and only in this list: Saul is still a collaborator in Homework.
	assert query("SELECT ListID, Role FROM ListMembers WHERE UserID = %s ORDER BY ListID",
		(saul,)) == [(groceries, "Owner"), (homework, "Colab")]


def test_member_set_role_demotes_one_of_two_owners(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Owner")
	with app.app_context():
		assert members.member_set_role(list_id, "saul", ROLES.Colab) == "changed"
		assert members.member_role(list_id, saul) == ROLES.Colab
		assert members.member_role(list_id, henry) == ROLES.Owner


def test_member_set_role_keeps_the_last_owner(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	with app.app_context():
		assert members.member_set_role(list_id, "Henry", ROLES.Colab) == "last_owner"
		assert members.member_role(list_id, henry) == ROLES.Owner


def test_member_set_role_to_the_same_role_is_changed(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	with app.app_context():
		# Henry stays the only owner, and Saul is already a collaborator.
		assert members.member_set_role(list_id, "Henry", ROLES.Owner) == "changed"
		assert members.member_set_role(list_id, "Saul", ROLES.Colab) == "changed"
		assert members.member_role(list_id, henry) == ROLES.Owner
		assert members.member_role(list_id, saul) == ROLES.Colab


def test_member_set_role_of_an_unknown_name_or_a_non_member(app, query):
	add_user(query, "Outsider")
	list_id = add_list(query)
	with app.app_context():
		assert members.member_set_role(list_id, "nobody", ROLES.Owner) == "no_such_user"
		assert members.member_set_role(list_id, "Outsider", ROLES.Owner) == "not_member"
	assert query("SELECT COUNT(*) FROM ListMembers")[0][0] == 0


def add_task(query, list_id, text, assignee=None):
	query("INSERT INTO Items (ListID, Text, Assignee, OrderPlacement) VALUES (%s, %s, %s, 1)",
		(list_id, text, assignee))
	return query("SELECT MAX(ID) FROM Items")[0][0]


def test_member_remove_removes_a_collaborator_and_unassigns_their_tasks(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	groceries = add_list(query, "Groceries")
	homework = add_list(query, "Homework")
	add_member(query, groceries, henry, "Owner")
	add_member(query, groceries, saul, "Colab")
	add_member(query, homework, saul, "Owner")
	milk = add_task(query, groceries, "Milk", saul)
	eggs = add_task(query, groceries, "Eggs", henry)
	essay = add_task(query, homework, "Essay", saul)
	with app.app_context():
		assert members.member_remove(groceries, "Saul") == "removed"
	# Checked after the request, so these were committed.
	assert query("SELECT ListID FROM ListMembers WHERE UserID = %s", (saul,)) == [(homework,)]
	assert query("SELECT ID, Assignee FROM Items ORDER BY ID") == [
		(milk, None),   # Saul's task in Groceries is unassigned, but still there.
		(eggs, henry),  # Henry's task doesn't change.
		(essay, saul),  # Saul's task in another list doesn't change.
	]


def test_member_remove_one_of_two_owners(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Owner")
	with app.app_context():
		assert members.member_remove(list_id, "saul") == "removed"
		assert members.member_role(list_id, saul) is None
		assert members.member_role(list_id, henry) == ROLES.Owner


def test_member_remove_keeps_the_last_owner(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	milk = add_task(query, list_id, "Milk", henry)
	with app.app_context():
		assert members.member_remove(list_id, "Henry") == "last_owner"
		assert members.member_role(list_id, henry) == ROLES.Owner
	assert query("SELECT Assignee FROM Items WHERE ID = %s", (milk,)) == [(henry,)]


def test_member_remove_of_an_unknown_name_or_a_non_member(app, query):
	henry = add_user(query, "Henry")
	add_user(query, "Outsider")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	with app.app_context():
		assert members.member_remove(list_id, "nobody") == "no_such_user"
		assert members.member_remove(list_id, "Outsider") == "not_member"
	assert query("SELECT COUNT(*) FROM ListMembers")[0][0] == 1


class FailingConnection:
	"""Wraps this request's connection, so every DELETE fails on purpose."""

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
		if sql.startswith("DELETE"):
			raise RuntimeError("DELETE failed on purpose")
		return self.real.execute(sql, params)

	def __getattr__(self, name):
		return getattr(self.real, name)


def test_member_remove_changes_nothing_if_the_delete_fails(app, query, monkeypatch):
	# The UPDATE runs, then the DELETE fails. The rollback must undo the UPDATE
	# too, so the task keeps its assignee (CS174-11, slide 41).
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	list_id = add_list(query)
	add_member(query, list_id, henry, "Owner")
	add_member(query, list_id, saul, "Colab")
	milk = add_task(query, list_id, "Milk", saul)
	with app.app_context():
		real = members.get_db()
		monkeypatch.setattr(members, "get_db", lambda: FailingConnection(real))
		with pytest.raises(RuntimeError):
			members.member_remove(list_id, "Saul")
		# Without a rollback, this commit would save the UPDATE.
		real.commit()
	assert query("SELECT Assignee FROM Items WHERE ID = %s", (milk,)) == [(saul,)]
	assert query("SELECT COUNT(*) FROM ListMembers WHERE UserID = %s", (saul,)) == [(1,)]
