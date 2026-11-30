"""The /lists/... routes."""

from flask import Blueprint, jsonify, request

from models import items, lists, members, users
from routes import ensure_args

bp = Blueprint("lists", __name__)

@bp.route("/", methods=["GET"])
def lists_root():
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)

	if not worked:
		return value, 401
	else:
		return lists.lists_of_user(value)

@bp.route("/new", methods=["POST"])
def lists_new():
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)

	if not worked:
		return value, 401
	else:
		return jsonify(lists.list_create(value, "New list"))

@bp.route("/<int:list_id>", methods=["GET"])
def lists_id(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is not None:
		return the_list
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>", methods=["DELETE"])
def lists_id_delete(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner:
		return jsonify(success=True) if lists.list_delete(list_id) else ("Nonexistant list", 404)
	else:
		return "User is not Owner of the requested list", 403

@bp.route("/<int:list_id>/rename", methods=["POST"])
@ensure_args(["name"])
def lists_id_rename(list_id ):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is not None:
		return jsonify(success=True) if lists.list_rename(list_id, request.form["name"]) else ("Nonexistant list", 404)
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/items", methods=["GET"])
def lists_id_items(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is not None:
		return items.items_of_list(list_id)
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/items/new", methods=["POST"])
def lists_id_items_new(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is not None:
		return jsonify(items.item_create(list_id, ""))
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/items/<int:item_id>", methods=["GET"])
def lists_id_items_id(list_id, item_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	else:
		if members.member_role(list_id, value) is not None:
			the_item = items.item_get(list_id, item_id)
			return the_item if the_item is not None else ("Nonexistant item", 404)
		else:
			return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/items/<int:item_id>", methods=["PATCH"])
def lists_id_items_id_patch(list_id, item_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)
	the_item = items.item_get(list_id, item_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is None:
		return "User does not have access to the requested list", 403
	elif the_item is None:
		return "Nonexistant item", 404
	else:
		updated_values = {}

		assignee = request.form.get("assignee")
		if assignee is None:
			updated_values["assignee"] = the_item["Assignee"]
		elif assignee == "":
			updated_values["assignee"] = None
		else:
			try:
				assignee = int(assignee)
			except ValueError:
				return "Invalid assignee", 400
			if members.member_role(list_id, assignee) is None:
				return "Assignee does not have access to the requested list", 403
			updated_values["assignee"] = assignee

		state = request.form.get("state")
		if state:
			try:
				updated_values["state"] = items.STATES(int(state))
			except ValueError:
				return "Invalid state", 400
		else:
			updated_values["state"] = the_item["State"]

		updated_values["text"] = request.form.get("text", the_item["Text"])

		return jsonify(success=True) if items.item_update(list_id, item_id, **updated_values) else ("Nonexistant item", 404)

@bp.route("/<int:list_id>/items/<int:item_id>", methods=["DELETE"])
def lists_id_items_id_delete(list_id, item_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)
	the_item = items.item_get(list_id, item_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif the_item is None:
		return "Nonexistant item", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner or value == the_item["Assignee"]:
		return jsonify(success=True) if items.item_delete(list_id, item_id) else ("Nonexistant item", 404)
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/members", methods=["GET"])
def lists_id_members(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) is not None:
		return members.members_of_list(list_id)
	else:
		return "User does not have access to the requested list", 403

@bp.route("/<int:list_id>/members/add", methods=["POST"])
@ensure_args(["username"])
def lists_id_members_add(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner:
		match members.member_add(list_id, request.form["username"]):
			case "added": return jsonify(success=True)
			case "no_such_user": return "Nonexistant user", 404
			case "already_member": return "User is already a member of the list", 400
	else:
		return "User is not Owner of the requested list", 403

@bp.route("/<int:list_id>/members/addOwner", methods=["POST"])
@ensure_args(["username"])
def lists_id_members_addOwner(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)

	the_list = lists.list_get(list_id)
	promoted_username = request.form["username"]
	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner:
		match members.member_set_role(list_id, promoted_username, members.ROLES.Owner):
			case "changed" | "last_owner": return jsonify(success=True)
			case "no_such_user": return "Nonexistant user", 400
			case "not_member":
				match members.member_add(list_id, request.form["username"], members.ROLES.Owner):
					case "added": return jsonify(success=True)
					case "no_such_user": return "Nonexistant user", 400
					case "already_member": return "THIS SHOULD NEVER HAPPEN", 500
	else:
		return "User is not Owner of the requested list", 403

@bp.route("/<int:list_id>/members/remove", methods=["POST"])
@ensure_args(["username"])
def lists_id_members_remove(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)
	removed_username = request.form["username"]

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner:
		match members.member_remove(list_id, removed_username):
			case "removed": return jsonify(success=True)
			case "no_such_user" | "not_member": return "User is not a member of the list", 400
			case "last_owner": return "That's the last owner of the list", 400
	else:
		return "User is not Owner of the requested list", 403

@bp.route("/<int:list_id>/members/removeOwner", methods=["POST"])
@ensure_args(["username"])
def lists_id_members_removeOwner(list_id):
	token = request.cookies.get("token")
	value, worked = users.user_of_token(token)
	the_list = lists.list_get(list_id)
	demoted_username = request.form["username"]

	if not worked:
		return value, 401
	elif the_list is None:
		return "Nonexistant list", 404
	elif members.member_role(list_id, value) == members.ROLES.Owner:
		match members.member_set_role(list_id, demoted_username, members.ROLES.Colab):
			case "changed": return jsonify(success=True)
			case "not_member" | "no_such_user": return "User is not a member of the list", 400
			case "last_owner": return "That's the last owner of the list", 400
	else:
		return "User is not Owner of the requested list", 403
