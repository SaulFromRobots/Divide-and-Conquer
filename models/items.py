"""Task (item) queries for the task routes in routes/lists.py.

Every function returns plain Python data, and the route decides the HTTP
status code (CS174-10, slide 60). The routes check access first, with
members.member_role(), before they call these.

A task is a dict with the keys ID, ListID, Text, Assignee (a user ID, or
None when nobody is assigned), State, and OrderPlacement. State is a STATES
member, for example STATES.NoProgress, not the words from the database.
Every function takes the list's ID too, and every query checks it, so nobody
can reach another list's task by changing the URL (CS174-22, slide 7).
"""
from enum import Enum

from db import get_db

# The numbers match the order of the State enum in schema.sql.
STATES = Enum("State", [("NoProgress", 1), ("InProgress", 2), ("Done", 3)])


def _task_from_row(row):
	"""Turn one row from a dictionary cursor into a task dict.

	The SELECTs read State with CAST(State AS UNSIGNED), so the row has the
	state's number (1, 2, or 3), and STATES() turns it into a STATES member.
	The _ at the start of the name means only this file uses it.
	"""
	row["State"] = STATES(row["State"])
	return row


def items_of_list(list_id):
	"""Return every task in a list, sorted by OrderPlacement.

	Returns a list of task dicts, each with State as a STATES member.
	A list with no tasks gets [].
	"""
	cursor = get_db().cursor(dictionary=True)
	# Without ORDER BY, SQL promises no order (CS174-11, slide 28). ID breaks
	# a tie, so the order stays the same even if two tasks share a place.
	cursor.execute(
		"SELECT ID, ListID, Text, Assignee, CAST(State AS UNSIGNED) AS State,"
		" OrderPlacement FROM Items"
		" WHERE ListID = %s"
		" ORDER BY OrderPlacement, ID",
		(list_id,),
	)
	return [_task_from_row(row) for row in cursor.fetchall()]


def item_get(list_id, item_id):
	"""Return one task of a list, or None if that list has no such task.

	The task dict has State as a STATES member.
	"""
	cursor = get_db().cursor(dictionary=True)
	# Both IDs are in the WHERE, so a task of another list gives None, even
	# with the right task ID (CS174-22, slide 7).
	cursor.execute(
		"SELECT ID, ListID, Text, Assignee, CAST(State AS UNSIGNED) AS State,"
		" OrderPlacement FROM Items"
		" WHERE ListID = %s AND ID = %s",
		(list_id, item_id),
	)
	row = cursor.fetchone()
	if row is None:
		return None
	return _task_from_row(row)


def item_create(list_id, text, assignee=None):
	"""Add a task to the end of a list. Its State starts as STATES.NoProgress.

	assignee is a user ID, or None. The route checks first that the assignee
	is a member of the list (members.member_role).
	Returns the new task's ID.
	"""
	db = get_db()
	cursor = db.cursor(dictionary=True)
	try:
		# The new task goes one place after the list's last task, and an
		# empty list starts at 1. MAX, not COUNT, because a delete can leave
		# gaps in the places. FOR UPDATE reads the newest rows and locks them
		# until the commit, so two new tasks in the same list wait for each
		# other and can't get the same place.
		cursor.execute(
			"SELECT COALESCE(MAX(OrderPlacement), 0) + 1 AS NextPlace"
			" FROM Items WHERE ListID = %s FOR UPDATE",
			(list_id,),
		)
		next_place = cursor.fetchone()["NextPlace"]
		# State isn't in the INSERT, so it gets its default, 'No progress'.
		cursor.execute(
			"INSERT INTO Items (ListID, Text, Assignee, OrderPlacement)"
			" VALUES (%s, %s, %s, %s)",
			(list_id, text, assignee, next_place),
		)
		item_id = cursor.lastrowid
		db.commit()
	except Exception:
		# Undo, and end the lock now. Then raise the same error again, so the
		# route still sees it (CS174-11, slide 41).
		db.rollback()
		raise
	return item_id


def item_update(list_id, item_id, text, assignee, state):
	"""Replace a task's Text, Assignee, and State.

	assignee is a user ID, or None. state is a STATES member, which the route
	makes from the client's number with items.STATES(number). The route checks
	first that the assignee is a member of the list.
	Returns True, or False if that list has no such task.
	"""
	db = get_db()
	cursor = db.cursor()
	# state.value is 1, 2, or 3, and MySQL saves 2 as 'In progress', because
	# the numbers match the order of the State enum in schema.sql.
	cursor.execute(
		"UPDATE Items SET Text = %s, Assignee = %s, State = %s"
		" WHERE ListID = %s AND ID = %s",
		(text, assignee, state.value, list_id, item_id),
	)
	# The FOUND_ROWS flag in db.py makes this 1 even when nothing changed.
	found = cursor.rowcount
	db.commit()
	return found == 1


def item_delete(list_id, item_id):
	"""Delete a task.

	Returns True, or False if that list has no such task.
	"""
	db = get_db()
	cursor = db.cursor()
	cursor.execute(
		"DELETE FROM Items WHERE ListID = %s AND ID = %s",
		(list_id, item_id),
	)
	deleted = cursor.rowcount
	db.commit()
	return deleted == 1
