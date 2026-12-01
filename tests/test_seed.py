"""seed.sql and reset_db.py: the demo data (Phase 4).

reset_db.reset() rebuilds dac_test from schema.sql and seed.sql, the same way
it rebuilds dac_dev. Then each demo user logs in through the real login route
and sees the right lists (guide 4.1).
"""
import mysql.connector
import pytest
from mysql.connector.errors import IntegrityError

import reset_db

DEMO_LOGINS = {"Alice": "demo-alice", "Bob": "demo-bob", "Carol": "demo-carol"}


def log_in(app, username, password):
	client = app.test_client()
	response = client.post("/user/login", data={"username": username, "password": password})
	return client, response


def run_seed_only(settings):
	"""Run seed.sql on a database that already has its tables, like the shared database."""
	cxn = mysql.connector.connect(**settings)
	try:
		cursor = cxn.cursor()
		for statement in reset_db.sql_statements(reset_db.ROOT / "seed.sql"):
			cursor.execute(statement)
		cxn.commit()
	finally:
		cxn.close()


def test_each_demo_user_logs_in_and_sees_the_right_lists(app):
	reset_db.reset(app.config["DATABASE"])
	expected = {
		"Alice": ["Groceries", "Team project"],
		"Bob": ["Groceries", "Team project"],
		"Carol": ["Team project", "Weekend"],
	}
	for name, password in DEMO_LOGINS.items():
		client, response = log_in(app, name, password)
		# A good login redirects to the home page and sets the token cookie.
		assert response.status_code == 302, name
		names = [the_list["Name"] for the_list in client.get("/lists/").get_json()]
		assert sorted(names) == expected[name]


def test_a_wrong_demo_password_does_not_log_in(app):
	reset_db.reset(app.config["DATABASE"])
	_, response = log_in(app, "Alice", "demo-bob")
	assert response.status_code == 401


def test_the_seed_has_everything_the_demo_needs(app, query):
	reset_db.reset(app.config["DATABASE"])
	assert query("SELECT COUNT(*) FROM Users") == [(3,)]
	assert query("SELECT COUNT(*) FROM Lists") == [(3,)]
	assert query("SELECT COUNT(*) FROM Items") == [(8,)]
	# Tasks in every state (ENUM columns sort by their order in schema.sql).
	assert query("SELECT DISTINCT State FROM Items ORDER BY State") == [
		("No progress",), ("In progress",), ("Done",)]
	# Some tasks have nobody assigned.
	assert query("SELECT COUNT(*) FROM Items WHERE Assignee IS NULL") == [(3,)]
	# Groceries is shared: Alice is the owner, and Bob is a collaborator.
	assert query(
		"SELECT Users.Name, ListMembers.Role FROM ListMembers"
		" JOIN Users ON Users.ID = ListMembers.UserID"
		" JOIN Lists ON Lists.ID = ListMembers.ListID"
		" WHERE Lists.Name = 'Groceries' ORDER BY Users.Name") == [("Alice", "Owner"), ("Bob", "Colab")]


def test_the_seed_follows_the_rules_the_database_cannot_check(app, query):
	# Our design's rules that live in the code, not in the database.
	reset_db.reset(app.config["DATABASE"])
	# Every assignee is a member of that task's list.
	assert query(
		"SELECT COUNT(*) FROM Items LEFT JOIN ListMembers"
		" ON ListMembers.ListID = Items.ListID AND ListMembers.UserID = Items.Assignee"
		" WHERE Items.Assignee IS NOT NULL AND ListMembers.UserID IS NULL") == [(0,)]
	# Every list has at least one owner.
	assert query(
		"SELECT COUNT(*) FROM Lists WHERE ID NOT IN"
		" (SELECT ListID FROM ListMembers WHERE Role = 'Owner')") == [(0,)]
	# Each list's places start at 1, with no place used twice.
	assert query(
		"SELECT ListID, MIN(OrderPlacement), COUNT(*), COUNT(DISTINCT OrderPlacement)"
		" FROM Items GROUP BY ListID ORDER BY ListID") == [(1, 1, 3, 3), (2, 1, 3, 3), (3, 1, 2, 2)]


def test_the_seed_works_after_people_have_signed_up(app, client, query):
	# On the shared database, people sign up before the seed runs, so the demo
	# users don't get IDs 1 to 3. The seed finds each ID by name instead.
	client.post("/users/new", data={"username": "henry", "email": "henry@example.com"})
	run_seed_only(app.config["DATABASE"])
	assert query(
		"SELECT COUNT(*) FROM ListMembers JOIN Users ON Users.ID = ListMembers.UserID"
		" WHERE Users.Name = 'henry'") == [(0,)]
	alice, response = log_in(app, "Alice", "demo-alice")
	assert response.status_code == 302
	names = [the_list["Name"] for the_list in alice.get("/lists/").get_json()]
	assert sorted(names) == ["Groceries", "Team project"]


def test_a_second_seed_adds_nothing(app, query):
	# The names are UNIQUE, so a second run stops at its first INSERT.
	reset_db.reset(app.config["DATABASE"])
	with pytest.raises(IntegrityError):
		run_seed_only(app.config["DATABASE"])
	assert query(
		"SELECT (SELECT COUNT(*) FROM Users), (SELECT COUNT(*) FROM Lists),"
		" (SELECT COUNT(*) FROM ListMembers), (SELECT COUNT(*) FROM Items)") == [(3, 3, 6, 8)]


@pytest.mark.parametrize("change", [{"database": "shared_team_db"}, {"host": "db.example.com"}])
def test_reset_refuses_anything_but_dac_dev_or_dac_test_here(app, query, change):
	# It stops before it connects, so the shared database is never dropped.
	settings = dict(app.config["DATABASE"], **change)
	with pytest.raises(SystemExit):
		reset_db.reset(settings)
	# dac_test wasn't touched either: it still has its tables.
	assert query("SELECT SchemaVersion FROM InstanceGlobals") == [(2,)]
