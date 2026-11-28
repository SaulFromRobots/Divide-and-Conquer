"""List queries for routes/lists.py.

Phase 3 replaces the stubs with real queries, one function at a time. A
function that still raises NotImplementedError is a stub, and the names and
inputs below won't change. Every function returns plain Python data, and the
route decides the HTTP status code. The routes check access first, with
members.member_role(), before they call these.
"""
from db import get_db
from models.members import ROLES


def lists_of_user(user_id):
	"""Return every list the user is a member of, as owner or collaborator.

	Returns a list of dicts with the keys ID and Name, sorted by ID, for
	example [{"ID": 3, "Name": "Groceries"}]. A user with no lists gets [].
	"""
	# A dictionary cursor returns each row as a dict with the column names.
	cursor = get_db().cursor(dictionary=True)
	cursor.execute(
		"SELECT Lists.ID, Lists.Name FROM Lists"
		" JOIN ListMembers ON ListMembers.ListID = Lists.ID"
		" WHERE ListMembers.UserID = %s"
		" ORDER BY Lists.ID",
		(user_id,),
	)
	return cursor.fetchall()


def list_get(list_id):
	"""Return one list as a dict, or None if there is no list with that ID.

	The dict has the keys ID, Name, Owners, and Collaborators, like the Lists
	table in our spec. Owners and Collaborators are lists of user IDs, sorted.
	Each member is in only one of them, because each member has one role
	(team decision, Nov 28): an owner is under Owners only.
	"""
	cursor = get_db().cursor(dictionary=True)
	cursor.execute("SELECT ID, Name FROM Lists WHERE ID = %s", (list_id,))
	the_list = cursor.fetchone()
	if the_list is None:
		return None
	# CAST gives the role's number (1 or 2), which ROLES() turns back into
	# ROLES.Owner or ROLES.Colab.
	cursor.execute(
		"SELECT UserID, CAST(Role AS UNSIGNED) AS Role FROM ListMembers"
		" WHERE ListID = %s ORDER BY UserID",
		(list_id,),
	)
	members = cursor.fetchall()
	the_list["Owners"] = [m["UserID"] for m in members if ROLES(m["Role"]) == ROLES.Owner]
	the_list["Collaborators"] = [m["UserID"] for m in members if ROLES(m["Role"]) == ROLES.Colab]
	return the_list


def list_create(user_id, name):
	"""Create a list called name, with the user as its owner.

	Returns the new list's ID. The list and its owner are saved together in
	one transaction: if one fails, neither is saved (CS174-11, slide 41).
	"""
	db = get_db()
	cursor = db.cursor()
	try:
		cursor.execute("INSERT INTO Lists (Name) VALUES (%s)", (name,))
		list_id = cursor.lastrowid
		# ROLES.Owner.value is 1, and MySQL saves 1 as 'Owner', because the
		# numbers match the order of the Role enum in schema.sql.
		cursor.execute(
			"INSERT INTO ListMembers (ListID, UserID, Role) VALUES (%s, %s, %s)",
			(list_id, user_id, ROLES.Owner.value),
		)
		db.commit()
	except Exception:
		# Undo the first INSERT too, so a list never exists without an owner.
		# Then raise the same error again, so the route still sees it.
		db.rollback()
		raise
	return list_id


def list_rename(list_id, name):
	"""Change a list's name.

	Returns True, or False if there is no list with that ID.
	"""
	db = get_db()
	cursor = db.cursor()
	cursor.execute("UPDATE Lists SET Name = %s WHERE ID = %s", (name, list_id))
	# The FOUND_ROWS flag in db.py makes this 1 even when the name is the same.
	found = cursor.rowcount
	db.commit()
	return found == 1


def list_delete(list_id):
	"""Delete a list, together with its tasks and its members.

	Returns True, or False if there is no list with that ID.
	"""
	db = get_db()
	cursor = db.cursor()
	# ON DELETE CASCADE in schema.sql deletes the list's tasks and members too,
	# in the same statement, so they go together or not at all.
	cursor.execute("DELETE FROM Lists WHERE ID = %s", (list_id,))
	deleted = cursor.rowcount
	db.commit()
	return deleted == 1
