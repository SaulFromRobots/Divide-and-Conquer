"""models/lists.py: list queries on dac_test (Phase 3).

Each test calls a model function inside an app context, because get_db()
needs the app. Then it checks the tables directly with the query fixture.
"""
import mysql.connector
import pytest

from db import get_db
from models import lists

FOREIGN_KEY_FAILS = 1452


def add_user(query, name):
	query("INSERT INTO Users (Name, Email, HashedPass, Color) VALUES (%s, %s, %s, %s)",
		(name, name + "@example.com", "x", "000000"))
	return query("SELECT ID FROM Users WHERE Name = %s", (name,))[0][0]


def add_member(query, list_id, user_id, role="Colab"):
	query("INSERT INTO ListMembers (ListID, UserID, Role) VALUES (%s, %s, %s)",
		(list_id, user_id, role))


def add_task(query, list_id, text="Buy milk", order=0):
	query("INSERT INTO Items (ListID, Text, OrderPlacement) VALUES (%s, %s, %s)",
		(list_id, text, order))


def test_list_create_saves_the_list_and_its_owner(app, query):
	henry = add_user(query, "Henry")
	with app.app_context():
		list_id = lists.list_create(henry, "Groceries")
	assert query("SELECT Name FROM Lists WHERE ID = %s", (list_id,)) == [("Groceries",)]
	assert query("SELECT UserID, Role FROM ListMembers WHERE ListID = %s", (list_id,)) == [(henry, "Owner")]


def test_a_failed_list_create_saves_nothing(app, query):
	with app.app_context():
		# There is no user 999, so the owner INSERT fails with error 1452.
		with pytest.raises(mysql.connector.Error) as caught:
			lists.list_create(999, "Orphan")
		assert caught.value.errno == FOREIGN_KEY_FAILS
		# Commit on the same connection. Without the rollback in list_create,
		# this would save a list with no owner, and the count below would be 1.
		get_db().commit()
	assert query("SELECT COUNT(*) FROM Lists")[0][0] == 0
	assert query("SELECT COUNT(*) FROM ListMembers")[0][0] == 0


def test_list_create_saves_quotes_and_sql_as_plain_text(app, query):
	# A %s parameter keeps the name as data, so it never runs as SQL
	# (CS174-18, slide 42).
	henry = add_user(query, "Henry")
	tricky = "Mom's list'); DROP TABLE Lists; --"
	with app.app_context():
		list_id = lists.list_create(henry, tricky)
	assert query("SELECT Name FROM Lists WHERE ID = %s", (list_id,)) == [(tricky,)]


def test_lists_of_user_with_no_lists_is_empty(app, query):
	henry = add_user(query, "Henry")
	with app.app_context():
		assert lists.lists_of_user(henry) == []


def test_lists_of_user_shows_owned_and_shared_lists_in_order(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	with app.app_context():
		groceries = lists.list_create(henry, "Groceries")
		trip = lists.list_create(saul, "Trip")
		lists.list_create(saul, "Saul's own list")
	# Henry is a collaborator on Saul's trip, but not on Saul's own list.
	add_member(query, trip, henry)
	with app.app_context():
		assert lists.lists_of_user(henry) == [
			{"ID": groceries, "Name": "Groceries"},
			{"ID": trip, "Name": "Trip"},
		]


def test_list_delete_removes_the_list_its_tasks_and_members(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	with app.app_context():
		groceries = lists.list_create(henry, "Groceries")
		other = lists.list_create(henry, "Other list")
	add_member(query, groceries, saul)
	add_task(query, groceries)
	with app.app_context():
		assert lists.list_delete(groceries) is True
	# Only that list is gone, with its tasks and members. The users stay.
	assert query("SELECT ID FROM Lists") == [(other,)]
	assert query("SELECT COUNT(*) FROM ListMembers WHERE ListID = %s", (groceries,))[0][0] == 0
	assert query("SELECT COUNT(*) FROM Items")[0][0] == 0
	assert query("SELECT COUNT(*) FROM Users")[0][0] == 2


def test_list_delete_of_a_missing_list_is_false(app, query):
	with app.app_context():
		assert lists.list_delete(999) is False


def test_list_get_of_a_missing_list_is_none(app):
	with app.app_context():
		assert lists.list_get(999) is None


def test_list_get_puts_each_member_under_one_role(app, query):
	henry = add_user(query, "Henry")
	saul = add_user(query, "Saul")
	beezy = add_user(query, "Beezy")
	anahi = add_user(query, "Anahi")
	with app.app_context():
		list_id = lists.list_create(henry, "Groceries")
	add_member(query, list_id, saul, "Owner")
	add_member(query, list_id, anahi)
	add_member(query, list_id, beezy)
	with app.app_context():
		# Owners are only under Owners, and both lists are sorted by user ID.
		assert lists.list_get(list_id) == {
			"ID": list_id,
			"Name": "Groceries",
			"Owners": [henry, saul],
			"Collaborators": [beezy, anahi],
		}


def test_list_rename_changes_only_that_list(app, query):
	henry = add_user(query, "Henry")
	with app.app_context():
		groceries = lists.list_create(henry, "Groceries")
		other = lists.list_create(henry, "Other list")
		assert lists.list_rename(groceries, "Food") is True
	assert query("SELECT Name FROM Lists WHERE ID = %s", (groceries,)) == [("Food",)]
	assert query("SELECT Name FROM Lists WHERE ID = %s", (other,)) == [("Other list",)]


def test_list_rename_to_the_same_name_is_still_true(app, query):
	# Without the FOUND_ROWS flag in db.py, MySQL counts 0 changed rows here.
	henry = add_user(query, "Henry")
	with app.app_context():
		list_id = lists.list_create(henry, "Groceries")
		assert lists.list_rename(list_id, "Groceries") is True


def test_list_rename_of_a_missing_list_is_false(app):
	with app.app_context():
		assert lists.list_rename(999, "Food") is False
