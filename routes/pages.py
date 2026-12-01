"""Page routes. For now only the home page, moved from router.py without changing behavior."""
from flask import Blueprint, redirect, render_template, request

from models import users

bp = Blueprint("pages", __name__)

def logged_in_user():
    """Return the logged-in user's ID, or None if nobody is logged in."""
    value, worked = users.user_of_token(request.cookies.get("token"))
    return value if worked else None

@bp.route('/')
def home():
	id, logged_in = users.user_of_token(request.cookies.get("token"))
	return render_template("beta.html", logged_in = logged_in, user_id = id)

@bp.route("/login")
def login_page():
    if logged_in_user() is not None:
        return redirect("/app")
    return render_template("login.html")

@bp.route("/signup")
def signup_page():
    if logged_in_user() is not None:
        return redirect("/app")
    return render_template("signup.html")

@bp.route("/account")
def account_page():
    if logged_in_user() is None:
        return redirect("/login")
    return render_template("account.html")

@bp.route("/app")
def lists_page():
    user_id = logged_in_user()
    if user_id is None:
        return redirect("/login")
    return render_template("app.html", user_id=user_id)

@bp.route("/lists/<int:list_id>/app")
def list_page(list_id):
    user_id = logged_in_user()
    if user_id is None:
        return redirect("/login")
    return render_template("list.html", list_id=list_id, user_id=user_id)