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
