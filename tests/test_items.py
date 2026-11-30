"""models/items.py: task queries on dac_test (Phase 3).

Each test calls a model function inside an app context, because get_db()
needs the app. The helpers add rows directly with the query fixture. The
checks after a write use the query fixture too: it has its own connection,
so it only sees what the model function committed.
"""
import pytest
from mysql.connector import errorcode
from mysql.connector.errors import IntegrityError

from models import items
from models.items import STATES


def add_user(query, name, color="000000"):
	query("INSERT INTO Users (Name, Email, HashedPass, Color) VALUES (%s, %s, %s, %s)",
		(name, name + "@example.com", "x", color))
	return query("SELECT ID FROM Users WHERE Name = %s", (name,))[0][0]


def add_list(query, name="Groceries"):
	query("INSERT INTO Lists (Name) VALUES (%s)", (name,))
	return query("SELECT MAX(ID) FROM Lists")[0][0]


def add_task(query, list_id, text, place, state="No progress", assignee=None):
	query("INSERT INTO Items (ListID, Text, Assignee, State, OrderPlacement)"
		" VALUES (%s, %s, %s, %s, %s)", (list_id, text, assignee, state, place))
	return query("SELECT MAX(ID) FROM Items")[0][0]


# items_of_list

def test_items_of_list_in_order_with_states(app, query):
	# The tasks are added out of order on purpose: the result follows
	# OrderPlacement, not the order the rows were added.
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	eggs = add_task(query, list_id, "Eggs", 2, "In progress", henry)
	milk = add_task(query, list_id, "Milk", 1)
	bread = add_task(query, list_id, "Bread", 3, "Done")
	with app.app_context():
		assert items.items_of_list(list_id) == [
			{"ID": milk, "ListID": list_id, "Text": "Milk", "Assignee": None,
				"State": STATES.NoProgress, "OrderPlacement": 1},
			{"ID": eggs, "ListID": list_id, "Text": "Eggs", "Assignee": henry,
				"State": STATES.InProgress, "OrderPlacement": 2},
			{"ID": bread, "ListID": list_id, "Text": "Bread", "Assignee": None,
				"State": STATES.Done, "OrderPlacement": 3},
		]


def test_items_of_list_shows_only_that_list(app, query):
	groceries = add_list(query, "Groceries")
	homework = add_list(query, "Homework")
	milk = add_task(query, groceries, "Milk", 1)
	add_task(query, homework, "Essay", 1)
	with app.app_context():
		assert [task["ID"] for task in items.items_of_list(groceries)] == [milk]


def test_items_of_an_empty_or_missing_list(app, query):
	list_id = add_list(query)
	with app.app_context():
		assert items.items_of_list(list_id) == []
		assert items.items_of_list(999) == []


# item_get

def test_item_get_returns_the_whole_task(app, query):
	# Eggs is task 2 in list 1. Different numbers on purpose: if the code
	# mixed up the list ID and the task ID, this test would fail.
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	add_task(query, list_id, "Milk", 1)
	eggs = add_task(query, list_id, "Eggs", 2, "Done", henry)
	with app.app_context():
		assert items.item_get(list_id, eggs) == {"ID": eggs, "ListID": list_id,
			"Text": "Eggs", "Assignee": henry, "State": STATES.Done, "OrderPlacement": 2}


def test_item_get_with_another_lists_id_is_none(app, query):
	# The right task ID with the wrong list finds nothing (CS174-22, slide 7).
	groceries = add_list(query, "Groceries")
	secret = add_list(query, "Someone else's list")
	milk = add_task(query, groceries, "Milk", 1)
	with app.app_context():
		assert items.item_get(secret, milk) is None


def test_item_get_of_a_missing_task_or_list_is_none(app, query):
	list_id = add_list(query)
	milk = add_task(query, list_id, "Milk", 1)
	with app.app_context():
		assert items.item_get(list_id, 999) is None
		assert items.item_get(999, milk) is None


# item_create

def test_item_create_adds_tasks_at_the_end(app, query):
	list_id = add_list(query)
	with app.app_context():
		milk = items.item_create(list_id, "Milk")
		eggs = items.item_create(list_id, "Eggs")
	# Checked with another connection, so item_create committed.
	assert query("SELECT ID, ListID, Text, Assignee, State, OrderPlacement"
		" FROM Items ORDER BY ID") == [
		(milk, list_id, "Milk", None, "No progress", 1),
		(eggs, list_id, "Eggs", None, "No progress", 2),
	]


def test_item_create_goes_after_the_last_place(app, query):
	# A delete can leave gaps, so the next place is the biggest place + 1,
	# not the number of tasks + 1.
	list_id = add_list(query)
	add_task(query, list_id, "Milk", 1)
	add_task(query, list_id, "Eggs", 5)
	with app.app_context():
		bread = items.item_create(list_id, "Bread")
	assert query("SELECT OrderPlacement FROM Items WHERE ID = %s", (bread,)) == [(6,)]


def test_item_create_starts_each_list_at_1(app, query):
	groceries = add_list(query, "Groceries")
	homework = add_list(query, "Homework")
	add_task(query, groceries, "Milk", 1)
	add_task(query, groceries, "Eggs", 2)
	with app.app_context():
		essay = items.item_create(homework, "Essay")
	assert query("SELECT ListID, OrderPlacement FROM Items WHERE ID = %s",
		(essay,)) == [(homework, 1)]


def test_item_create_reads_the_newest_rows(app, query):
	# Like the route: a SELECT comes first (the route's list_get and
	# member_role) and starts the transaction. Then another request adds Milk
	# and commits. A plain SELECT would still read the old snapshot, with no
	# tasks, and Eggs would get place 1 too. FOR UPDATE reads the newest rows.
	list_id = add_list(query)
	with app.app_context():
		assert items.items_of_list(list_id) == []
		add_task(query, list_id, "Milk", 1)
		eggs = items.item_create(list_id, "Eggs")
	assert query("SELECT OrderPlacement FROM Items WHERE ID = %s", (eggs,)) == [(2,)]


def test_item_create_saves_an_assignee(app, query):
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	with app.app_context():
		milk = items.item_create(list_id, "Milk", henry)
	assert query("SELECT Assignee FROM Items WHERE ID = %s", (milk,)) == [(henry,)]


def test_item_create_saves_quotes_sql_and_emoji_as_plain_text(app, query):
	# Parameterized queries send the text as data, never as SQL
	# (CS174-18, slide 42). utf8mb4 keeps the emoji.
	list_id = add_list(query)
	texts = ["x' OR '1'='1", "Milk'); DROP TABLE Items; --", "Café ☕ 🥛"]
	with app.app_context():
		new_ids = [items.item_create(list_id, text) for text in texts]
		assert [items.item_get(list_id, new_id)["Text"] for new_id in new_ids] == texts
	assert query("SELECT COUNT(*) FROM Items") == [(3,)]


def test_item_create_in_a_missing_list_saves_nothing(app, query):
	# The foreign key refuses a task for a list that doesn't exist (error
	# 1452), and the error goes up to the route. The connection still works.
	list_id = add_list(query)
	with app.app_context():
		with pytest.raises(IntegrityError) as error:
			items.item_create(999, "Milk")
		assert error.value.errno == errorcode.ER_NO_REFERENCED_ROW_2
		eggs = items.item_create(list_id, "Eggs")
	assert query("SELECT ID, ListID FROM Items") == [(eggs, list_id)]


# item_update

def test_item_update_changes_all_three_values(app, query):
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	milk = add_task(query, list_id, "Milk", 1)
	eggs = add_task(query, list_id, "Eggs", 2)
	with app.app_context():
		assert items.item_update(list_id, eggs, "Brown eggs", henry, STATES.InProgress) is True
	assert query("SELECT ID, Text, Assignee, State, OrderPlacement FROM Items ORDER BY ID") == [
		(milk, "Milk", None, "No progress", 1),
		(eggs, "Brown eggs", henry, "In progress", 2),
	]


def test_item_update_with_the_same_values_is_true(app, query):
	# The task is found, so it's True even though nothing changes
	# (the FOUND_ROWS flag in db.py).
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	milk = add_task(query, list_id, "Milk", 1, "Done", henry)
	with app.app_context():
		assert items.item_update(list_id, milk, "Milk", henry, STATES.Done) is True


def test_item_update_can_unassign(app, query):
	henry = add_user(query, "Henry")
	list_id = add_list(query)
	milk = add_task(query, list_id, "Milk", 1, "In progress", henry)
	with app.app_context():
		assert items.item_update(list_id, milk, "Milk", None, STATES.InProgress) is True
	assert query("SELECT Assignee FROM Items WHERE ID = %s", (milk,)) == [(None,)]


def test_item_update_with_another_lists_id_changes_nothing(app, query):
	groceries = add_list(query, "Groceries")
	secret = add_list(query, "Someone else's list")
	milk = add_task(query, groceries, "Milk", 1)
	with app.app_context():
		assert items.item_update(secret, milk, "Hacked", None, STATES.Done) is False
	assert query("SELECT Text, State FROM Items WHERE ID = %s", (milk,)) == [("Milk", "No progress")]


def test_item_update_of_a_missing_task_is_false(app, query):
	list_id = add_list(query)
	with app.app_context():
		assert items.item_update(list_id, 999, "Milk", None, STATES.Done) is False


# item_delete

def test_item_delete_deletes_only_that_task(app, query):
	list_id = add_list(query)
	milk = add_task(query, list_id, "Milk", 1)
	eggs = add_task(query, list_id, "Eggs", 2)
	with app.app_context():
		assert items.item_delete(list_id, eggs) is True
	assert query("SELECT ID FROM Items") == [(milk,)]


def test_item_delete_with_another_lists_id_keeps_the_task(app, query):
	groceries = add_list(query, "Groceries")
	secret = add_list(query, "Someone else's list")
	milk = add_task(query, groceries, "Milk", 1)
	with app.app_context():
		assert items.item_delete(secret, milk) is False
	assert query("SELECT ID FROM Items") == [(milk,)]


def test_item_delete_of_a_missing_task_is_false(app, query):
	list_id = add_list(query)
	with app.app_context():
		assert items.item_delete(list_id, 999) is False
