"""List member queries for routes/members.py and the access checks.

Phase 3 replaces the stubs with real queries, one function at a time. A
function that still raises NotImplementedError is a stub, and the names and
inputs below won't change. Every function returns plain Python data, and the
route decides the HTTP status code.

A member has one of two roles, ROLES.Owner or ROLES.Colab (collaborator).
The functions take and return these ROLES members, not the words. In the
database, the role is the Role column of ListMembers. A list always keeps
at least one owner.
"""
from enum import Enum

from db import get_db

# The numbers match the order of the Role enum in schema.sql.
ROLES = Enum("Role", [("Owner",1), ("Colab",2)])

def member_role(list_id, user_id):
	"""Return the user's role in a list: ROLES.Owner, ROLES.Colab, or None.

	None means the user is not a member, or there is no such list. Every list
	route checks this first (directly, or through the list-member check in
	security.py), to decide whether the logged-in user may go on.
	"""
	cursor = get_db().cursor(dictionary=True)
	# Both IDs are in the WHERE, so a member of one list gets None for another
	# list (CS174-22, slide 7). CAST gives the role's number, 1 or 2.
	cursor.execute(
		"SELECT CAST(Role AS UNSIGNED) AS Role FROM ListMembers"
		" WHERE ListID = %s AND UserID = %s",
		(list_id, user_id),
	)
	row = cursor.fetchone()
	if row is None:
		return None
	return ROLES(row["Role"])


def members_of_list(list_id):
	"""Return a list's members, grouped by role.

	Returns {"Owners": [...], "Collaborators": [...]}, where each user is a
	dict with the keys ID, Name, and Color.
	"""
	raise NotImplementedError


def member_add(list_id, username, role=ROLES.Colab):
	"""Add a user to a list, by username, with the given role.

	role is a ROLES member, and the default is ROLES.Colab.
	Returns "added", "no_such_user", or "already_member". An existing
	member's role doesn't change here; use member_set_role for that.
	"""
	raise NotImplementedError


def member_set_role(list_id, username, role):
	"""Change a member's role to ROLES.Owner or ROLES.Colab.

	Returns "changed", "no_such_user", "not_member", or "last_owner". With
	"last_owner", nothing changed, because the list would have no owner left.
	"""
	raise NotImplementedError


def member_remove(list_id, username):
	"""Remove a user from a list. Their tasks in that list become unassigned.

	Returns "removed", "no_such_user", "not_member", or "last_owner". With
	"last_owner", nothing changed, because they are the list's only owner.
	"""
	raise NotImplementedError
