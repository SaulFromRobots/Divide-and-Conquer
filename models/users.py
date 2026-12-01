"""User and session queries, moved from model.py without changing behavior.

Each function gets this request's connection from get_db() instead of
sharing one connection, so ping(reconnect=True) is no longer needed.
"""
# https://realpython.com/python-sql-libraries
import secrets
import string
from random import randrange

from mysql.connector import errorcode
from mysql.connector.errors import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

SESSION_EXPIRE_MINUTES = 30
MIN_PASSWORD_LENGTH = 8

# If the token passed to the function is non-stale and exists, return the user ID associated with it. Otherwise return an error message.
def user_of_token(token):
	db = get_db()
	cursor = db.cursor()

	# Clear stale sessions
	cursor.execute("DELETE FROM Sessions WHERE LastUsed < NOW() - INTERVAL %s MINUTE", (SESSION_EXPIRE_MINUTES,))

	# Find the user ID
	cursor.execute("SELECT UserID FROM Sessions WHERE Token = %s", (token,))
	user = cursor.fetchone()
	if user is None:
		resp = ("Invalid or expired user token", False)
	else:
		resp = (user[0], True)
		# If the session exists, extend the timeout
		cursor.execute("UPDATE Sessions SET LastUsed = NOW() WHERE token = %s", (token,))
	db.commit()
	return resp

# Return the ID of the user with this username, or None if there is no such user.
# The match ignores case (and accents), because Users.Name uses the collation
# utf8mb4_0900_ai_ci on purpose (design question 1): "saul" finds "Saul".
def user_id_of_name(name):
	cursor = get_db().cursor()
	cursor.execute("SELECT ID FROM Users WHERE Name = %s", (name,))
	row = cursor.fetchone()
	if row is None:
		return None
	return row[0]

# All further functions perform actions corresponding to API endpoints

def user_login(username, password):
	db = get_db()
	cursor = db.cursor()

	cursor.execute("SELECT HashedPass, ID FROM Users WHERE Name = %s", (username,))
	try:
		[hashed_pass,user_id] = cursor.fetchall()[0]
		if not check_password_hash(hashed_pass, password):
			raise ValueError
	except:
		return "Bad username/password combination", 401

	token = secrets.token_urlsafe(192)

	cursor.execute("INSERT INTO Sessions (UserID, Token, LastUsed) VALUES (%s, %s, NOW())", (user_id, token))
	db.commit()
	return token, 200

def user_changeColor(color, user_id):
	color = color.removeprefix("#")
	db = get_db()
	cursor = db.cursor()

	if all(c in string.hexdigits for c in color):
		cursor.execute("UPDATE Users SET Color = %s WHERE ID = %s", (color, user_id))
		db.commit()
		return color, 200
	else:
		return "Invalid color value "+color, 400

# Change the user's name. Names are UNIQUE and ignore case (design question 1),
# so "SAUL" is taken when "saul" exists, but users may change the case of their
# own name.
def user_changeUsername(username, user_id):
	if not username.strip() or len(username) > 256:
		return "Username must be 1 to 256 characters", 400
	db = get_db()
	cursor = db.cursor()
	try:
		cursor.execute("UPDATE Users SET Name = %s WHERE ID = %s", (username, user_id))
		db.commit()
	except IntegrityError as error:
		db.rollback()
		if error.errno == errorcode.ER_DUP_ENTRY:
			return "Username already in use", 400
		raise
	return username, 200

# Change the user's password after checking the current one. The user's other
# sessions end, so an old login on another computer stops working. This one stays.
def user_changePassword(password, new_password, user_id, token):
	db = get_db()
	cursor = db.cursor()
	cursor.execute("SELECT HashedPass FROM Users WHERE ID = %s", (user_id,))
	row = cursor.fetchone()
	if row is None or not check_password_hash(row[0], password):
		return "Wrong password", 403
	if len(new_password) < MIN_PASSWORD_LENGTH:
		return f"The new password must be at least {MIN_PASSWORD_LENGTH} characters", 400
	try:
		cursor.execute("UPDATE Users SET HashedPass = %s WHERE ID = %s", (generate_password_hash(new_password), user_id))
		cursor.execute("DELETE FROM Sessions WHERE UserID = %s AND Token <> %s", (user_id, token))
		db.commit()
	except Exception:
		db.rollback()
		raise
	return "Password changed", 200

def user_logOut(token):
	db = get_db()
	cursor = db.cursor()

	cursor.execute("DELETE FROM Sessions WHERE Token = %s", (token,))
	db.commit()
	return "Goodbye", 200

def users_new(username, email):
	alphabet = string.ascii_letters + string.digits
	password = ''.join(secrets.choice(alphabet) for i in range(20))
	hashed_password = generate_password_hash(password)

	db = get_db()
	cursor = db.cursor()
	try:
		cursor.execute("INSERT INTO Users (Name, Email, HashedPass, Color) VALUES (%s, %s, %s, %s)", (username, email, hashed_password, "%06x" % randrange(16**6)))
		db.commit()
		return password, 200

	except IntegrityError:
		return "Username already in use", 400

def users_get(user_id):
	cursor = get_db().cursor(dictionary=True)
	cursor.execute("SELECT Name, Email, Color FROM Users WHERE ID = %s", (user_id,))
	the_user = cursor.fetchone()
	return the_user

# Delete the user's account in one transaction (CS174-11, slides 40-41).
# ListMembers.UserID is ON DELETE RESTRICT, so the memberships must go first:
# - A list where the user is the only member is deleted, with its tasks (CASCADE).
# - If the user is the last owner of a list that has other members, nothing is
#   deleted, and the message names those lists (like member_remove's "last_owner").
# Deleting the user also ends their sessions (CASCADE) and unassigns their tasks
# in the other lists (ON DELETE SET NULL).
def user_delete(user_id):
	db = get_db()
	cursor = db.cursor()
	try:
		# FOR UPDATE locks the member rows until the commit, so no role can change
		# while we check them (the same lock as member_remove).
		cursor.execute("SELECT ListID, Role = 'Owner' FROM ListMembers WHERE UserID = %s FOR UPDATE", (user_id,))
		memberships = cursor.fetchall()
		lists_alone = []
		lists_blocked = []
		for list_id, is_owner in memberships:
			cursor.execute(
				"SELECT COUNT(*), COALESCE(SUM(Role = 'Owner'), 0) FROM ListMembers"
				" WHERE ListID = %s AND UserID <> %s FOR UPDATE",
				(list_id, user_id))
			others, other_owners = cursor.fetchone()
			if others == 0:
				lists_alone.append(list_id)
			elif is_owner and other_owners == 0:
				lists_blocked.append(list_id)
		if lists_blocked:
			names = []
			for list_id in lists_blocked:
				cursor.execute("SELECT Name FROM Lists WHERE ID = %s", (list_id,))
				names.append(cursor.fetchone()[0])
			# End the transaction and its locks before saying no.
			db.rollback()
			return f"You're the last owner of {', '.join(names)}. Make someone else an owner first.", 400
		for list_id in lists_alone:
			cursor.execute("DELETE FROM Lists WHERE ID = %s", (list_id,))
		cursor.execute("DELETE FROM ListMembers WHERE UserID = %s", (user_id,))
		cursor.execute("DELETE FROM Users WHERE ID = %s", (user_id,))
		db.commit()
	except Exception:
		db.rollback()
		raise
	return "Account deleted", 200
