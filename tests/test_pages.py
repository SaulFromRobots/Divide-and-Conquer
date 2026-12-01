"""The page routes: who can open each page."""
import pytest

from tests.test_users import log_in, sign_up

# Pages that need a login, and pages for people who aren't logged in.
LOGIN_NEEDED = ["/app", "/account", "/lists/1/app"]
LOGGED_OUT_ONLY = ["/login", "/signup"]


def logged_in(client):
	"""Sign up and log in as alice."""
	password = sign_up(client).get_data(as_text=True)
	log_in(client, "alice", password)


@pytest.mark.parametrize("url", LOGIN_NEEDED)
def test_pages_send_a_logged_out_user_to_login(client, url):
	response = client.get(url)
	assert response.status_code == 302
	assert response.headers["Location"] == "/login"


@pytest.mark.parametrize("url", LOGIN_NEEDED)
def test_pages_open_for_a_logged_in_user(client, url):
	logged_in(client)
	assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", LOGGED_OUT_ONLY)
def test_login_and_signup_open_when_logged_out(client, url):
	assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", LOGGED_OUT_ONLY)
def test_login_and_signup_send_a_logged_in_user_to_their_lists(client, url):
	logged_in(client)
	response = client.get(url)
	assert response.status_code == 302
	assert response.headers["Location"] == "/app"


def test_an_expired_session_counts_as_logged_out(client, query):
	logged_in(client)
	query("UPDATE Sessions SET LastUsed = NOW() - INTERVAL 31 MINUTE")
	assert client.get("/app").headers["Location"] == "/login"


def test_list_page_gets_the_list_id(client):
	logged_in(client)
	assert b'data-list-id="42"' in client.get("/lists/42/app").data

def test_login_page_hides_the_password_and_announces_messages(client):
    page = client.get("/login").get_data(as_text=True)
    # type="password" shows dots, not the password itself.
    assert 'type="password" id="password"' in page
    # role="alert" makes screen readers read the error message out loud.
    assert 'id="message" class="message" role="alert"' in page
