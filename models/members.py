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

from mysql.connector import errorcode
from mysql.connector.errors import IntegrityError

from db import get_db
from models import users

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
	dict with the keys ID, Name, and Color, sorted by ID. Each member is in
	only one group, because each member has one role (team decision, Nov 28):
	an owner is under Owners only. A list with no members, or no such list,
	gives two empty lists.
	"""
	cursor = get_db().cursor(dictionary=True)
	# The join gets each member's name and color from Users (CS174-12,
	# slide 29). ORDER BY fixes the order, so it's the same every time.
	cursor.execute(
		"SELECT Users.ID, Users.Name, Users.Color,"
		" CAST(ListMembers.Role AS UNSIGNED) AS Role"
		" FROM ListMembers JOIN Users ON Users.ID = ListMembers.UserID"
		" WHERE ListMembers.ListID = %s"
		" ORDER BY Users.ID",
		(list_id,),
	)
	result = {"Owners": [], "Collaborators": []}
	for row in cursor.fetchall():
		user = {"ID": row["ID"], "Name": row["Name"], "Color": row["Color"]}
		if ROLES(row["Role"]) == ROLES.Owner:
			result["Owners"].append(user)
		else:
			result["Collaborators"].append(user)
	return result


def member_add(list_id, username, role=ROLES.Colab):
	"""Add a user to a list, by username, with the given role.

	role is a ROLES member, and the default is ROLES.Colab.
	Returns "added", "no_such_user", or "already_member". An existing
	member's role doesn't change here; use member_set_role for that.
	"""
	# user_id_of_name ignores case, like logging in (design question 1).
	user_id = users.user_id_of_name(username)
	if user_id is None:
		return "no_such_user"
	db = get_db()
	cursor = db.cursor()
	try:
		cursor.execute(
			"INSERT INTO ListMembers (ListID, UserID, Role) VALUES (%s, %s, %s)",
			(list_id, user_id, role.value),
		)
		db.commit()
	except IntegrityError as error:
		db.rollback()
		# The primary key (ListID, UserID) refuses a second row for the same
		# person, so the database itself finds an existing member
		# Any other error goes up to the route.
		if error.errno == errorcode.ER_DUP_ENTRY:
			return "already_member"
		raise
	return "added"


def member_set_role(list_id, username, role):
	"""Change a member's role to ROLES.Owner or ROLES.Colab.

	Returns "changed", "no_such_user", "not_member", or "last_owner". With
	"last_owner", nothing changed, because the list would have no owner left.
	"""
	user_id = users.user_id_of_name(username)
	if user_id is None:
		return "no_such_user"
	db = get_db()
	cursor = db.cursor(dictionary=True)
	try:
		# Read this list's members once. FOR UPDATE locks these rows until the
		# commit or rollback, so two requests can't each take away one of the
		# last two owners at the same time.
		cursor.execute(
			"SELECT UserID, CAST(Role AS UNSIGNED) AS Role FROM ListMembers"
			" WHERE ListID = %s FOR UPDATE",
			(list_id,),
		)
		roles = {row["UserID"]: ROLES(row["Role"]) for row in cursor.fetchall()}
		owners = [member_id for member_id, its_role in roles.items() if its_role == ROLES.Owner]
		# Each rollback ends the transaction, so the lock ends too.
		if user_id not in roles:
			db.rollback()
			return "not_member"
		if role == ROLES.Colab and owners == [user_id]:
			db.rollback()
			return "last_owner"
		# Both IDs are in the WHERE, so only this list changes.
		cursor.execute(
			"UPDATE ListMembers SET Role = %s WHERE ListID = %s AND UserID = %s",
			(role.value, list_id, user_id),
		)
		db.commit()
	except Exception:
		db.rollback()
		raise
	return "changed"


def member_remove(list_id, username):
	"""Remove a user from a list. Their tasks in that list become unassigned.

	Returns "removed", "no_such_user", "not_member", or "last_owner". With
	"last_owner", nothing changed, because they are the list's only owner.
	"""
	user_id = users.user_id_of_name(username)
	if user_id is None:
		return "no_such_user"
	db = get_db()
	cursor = db.cursor(dictionary=True)
	try:
		# Read and lock this list's members, like member_set_role does.
		cursor.execute(
			"SELECT UserID, CAST(Role AS UNSIGNED) AS Role FROM ListMembers"
			" WHERE ListID = %s FOR UPDATE",
			(list_id,),
		)
		roles = {row["UserID"]: ROLES(row["Role"]) for row in cursor.fetchall()}
		owners = [member_id for member_id, its_role in roles.items() if its_role == ROLES.Owner]
		if user_id not in roles:
			db.rollback()
			return "not_member"
		if owners == [user_id]:
			db.rollback()
			return "last_owner"
		# The database can't do this part: the user still exists, so the
		# foreign key's ON DELETE SET NULL never runs. Their tasks in this
		# list stay, but nobody is assigned to them anymore.
		cursor.execute(
			"UPDATE Items SET Assignee = NULL WHERE ListID = %s AND Assignee = %s",
			(list_id, user_id),
		)
		cursor.execute(
			"DELETE FROM ListMembers WHERE ListID = %s AND UserID = %s",
			(list_id, user_id),
		)
		# One commit for both changes: if anything fails, neither is saved
		# (CS174-11, slide 41).
		db.commit()
	except Exception:
		db.rollback()
		raise
	return "removed"
