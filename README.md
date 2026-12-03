# Divide and Conquer

A shared to-do list web app for groups, like students on a team project or open source contributors tracking issues. Users sign up, create lists, share them with other users as owners or collaborators, and add tasks that can be assigned to a list member and marked No progress, In progress, or Done.

**Team X (CS 174):** Anahi Carrasco Rodriguez, Haben Haile, Hyunjae Lee, Saul Statman

**Stack:** Python 3 with Flask, MySQL 8, and plain HTML, CSS, and JavaScript. The pages call the server's API with `fetch()`.

---

## Test logins

After loading the demo data (step 5 below), you can log in as:

| Username | Password     | Role in the demo lists                           |
| -------- | ------------ | ------------------------------------------------ |
| Alice    | `demo-alice` | Owner of Groceries; collaborator on Team project |
| Bob      | `demo-bob`   | Collaborator on Groceries; owner of Team project |
| Carol    | `demo-carol` | Owner of Team project and Weekend                |

These passwords are only for the demo accounts. New accounts get a random 20-character password at sign-up, shown once on the screen.

---

## Requirements

- **Python 3.12 or newer**
- **MySQL Server 8.0 or newer.** The schema uses the `utf8mb4_0900_ai_ci` collation, which MariaDB doesn't have.
- Git

---

## Install and run

Commands are shown for **macOS/Linux** and **Windows PowerShell** where they differ. Run them from the repo folder.

### 1. Get the code

```bash
git clone https://github.com/SaulFromRobots/Divide-and-Conquer.git
cd Divide-and-Conquer
```

### 2. Make a virtual environment and install the packages

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install Flask mysql-connector-python pytest
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install Flask mysql-connector-python pytest
```

If PowerShell says "running scripts is disabled", run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.

### 3. Create the database and a MySQL user

Log in as root with `mysql -u root -p`, then run, with a password of your choice:

```sql
CREATE USER 'dac'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL ON dac_dev.* TO 'dac'@'localhost';
GRANT ALL ON dac_test.* TO 'dac'@'localhost';
CREATE DATABASE dac_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
exit
```

`dac_dev` holds the app's data. `dac_test` is created and deleted by the tests.

On Windows, if `mysql` isn't found, add it to this terminal first:

```powershell
$env:Path += ";C:\Program Files\MySQL\MySQL Server 8.0\bin"
```

### 4. Configure the database connection

Copy the example settings file:

```bash
cp auth.example.json auth.json        # Windows: copy auth.example.json auth.json
```

Then put your MySQL password in `auth.json`:

```json
{
  "host": "localhost",
  "user": "dac",
  "password": "your-password",
  "database": "dac_dev"
}
```

`auth.json` is in `.gitignore`, so passwords never go into Git.

### 5. Build the tables and load the demo data

```bash
python reset_db.py
```

This deletes everything in `dac_dev`, runs `schema.sql`, then `seed.sql`. It refuses to run on any database except `dac_dev` or `dac_test` on this computer.

To build only the empty tables instead:

```bash
mysql -u dac -p dac_dev < schema.sql                      # macOS/Linux
Get-Content schema.sql | mysql -u dac -p dac_dev          # Windows PowerShell
```

### 6. Run the app

```bash
flask --app app run --port 5001
```

Open **http://localhost:5001/login**.

The app checks the database's schema version when it starts. If it stops with "schema version 1, but this code needs version 2", rebuild the database with step 5.

---

## Using the app

1. **Sign up** at `/signup`. The page shows your generated password once, so copy it.
2. **Log in** at `/login`. You land on **My lists** (`/app`).
3. **Create a list**, then rename or delete it.
4. **Open a list** to add tasks, edit their text, assign them to a member, change their state, and remove them.
5. **Share the list.** In the Members section, an owner adds other users by username and removes them.
6. **Account** (`/account`): change your username, color, or password; log out; or delete your account.

Sessions end after 30 minutes without use.

---

## Pages and API

### Pages

| URL                 | Page                                                   | Login needed                      |
| ------------------- | ------------------------------------------------------ | --------------------------------- |
| `/login`, `/signup` | Log in, sign up                                        | No (logged-in users go to `/app`) |
| `/app`              | My lists                                               | Yes                               |
| `/lists/<id>/app`   | One list: tasks and members                            | Yes                               |
| `/account`          | Username, color, password, delete account, and log out | Yes                               |

### API

All routes read form fields (`application/x-www-form-urlencoded`), not JSON. Success responses are JSON. Errors are plain text with a 4xx status.

| Method and route                       | What it does                                | Who may call it                |
| -------------------------------------- | ------------------------------------------- | ------------------------------ |
| `POST /users/new`                      | Sign up; returns the generated password     | Anyone                         |
| `POST /user/login`                     | Log in; sets the `token` cookie             | Anyone                         |
| `POST /user/logOut`                    | Log out                                     | Logged in                      |
| `POST /user/changeColor`               | Change your color                           | Logged in                      |
| `POST /user/changeUsername`            | Change your username                        | Logged in                      |
| `POST /user/changePassword`            | Change your password                        | Logged in                      |
| `GET /users/self`                      | Your name, email, and color                 | Logged in                      |
| `GET /users/<id>`                      | A user's name and color                     | Logged in                      |
| `DELETE /users/self`                   | Delete your account                         | Logged in                      |
| `GET /lists/`                          | Your lists                                  | Logged in                      |
| `POST /lists/new`                      | Create a list; returns its ID               | Logged in                      |
| `GET /lists/<id>`                      | One list, with its owners and collaborators | Members                        |
| `POST /lists/<id>/rename`              | Rename a list                               | Members                        |
| `DELETE /lists/<id>`                   | Delete a list, its tasks, and its members   | Owners                         |
| `GET /lists/<id>/items`                | The list's tasks                            | Members                        |
| `POST /lists/<id>/items/new`           | Add a task; returns its ID                  | Members                        |
| `GET /lists/<id>/items/<item>`         | One task                                    | Members                        |
| `PATCH /lists/<id>/items/<item>`       | Change a task's text, assignee, or state    | Members                        |
| `DELETE /lists/<id>/items/<item>`      | Delete a task                               | Owners, or the task's assignee |
| `GET /lists/<id>/members`              | The list's members, by role                 | Members                        |
| `POST /lists/<id>/members/add`         | Add a collaborator by username              | Owners                         |
| `POST /lists/<id>/members/remove`      | Remove a member                             | Owners                         |
| `POST /lists/<id>/members/addOwner`    | Make a user an owner                        | Owners                         |
| `POST /lists/<id>/members/removeOwner` | Make an owner a collaborator                | Owners                         |

A list always keeps at least one owner.

Changing your password needs your current password (`password`) and the new one (`newPassword`, at least 8 characters), and it logs out your other sessions. Deleting your account also deletes the lists where you're the only member, and your tasks in the other lists become unassigned. It's refused while you're the last owner of a list that has other members.

---

## Tests

```bash
pytest
```

The tests use a separate database, `dac_test`, which they drop and rebuild from `schema.sql` before every test. They refuse to run unless `auth.json` points to MySQL on this computer, so they can't touch shared data.

| File                                                                 | What it tests                                                               |
| -------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `test_schema.py`                                                     | Keys, constraints, and ON DELETE rules                                      |
| `test_users.py`, `test_lists.py`, `test_members.py`, `test_items.py` | The model functions                                                         |
| `test_pages.py`                                                      | Who can open each page                                                      |
| `test_lists_api.py`, `test_members_api.py`                           | Each list and member route with good input, bad input, and the wrong user   |
| `test_items_routes.py`, `test_lists_routes.py`                       | The task routes                                                             |
| `test_demo_flow.py`                                                  | The whole demo: sign up, share a list, assign a task, mark it done, log out |
| `test_seed.py`                                                       | The demo data and `reset_db.py`                                             |
| `test_app.py`                                                        | The schema-version check at startup                                         |

---

## Project structure

```
app.py              App factory: loads auth.json, registers the routes, checks the schema version
db.py               One MySQL connection per request
models/             SQL queries: users, lists, items (tasks), members
routes/             Flask blueprints: pages, users, lists
templates/          HTML pages
static/js/          Page scripts; api.js is the shared fetch() helper
static/css/         Styles
schema.sql          Tables, version 2
seed.sql            Demo users, lists, and tasks
reset_db.py         Rebuilds dac_dev from schema.sql and seed.sql
migrations/         How the shared database moved from version 1 to 2
tests/              pytest tests
```

---

## Known limitations

- No CSRF tokens yet on forms and `fetch()` calls.
- Sign-up doesn't check the username length or the email format on the server.
- The color check accepts hex values of the wrong length.
- Users can't change their email.
- Invitations and an admin console were left out of scope.
- Errors show as plain text, and there are no custom 404 or 500 pages.

---

## Outside libraries and resources

- [Flask](https://flask.palletsprojects.com/): web framework, including Jinja templates and Werkzeug password hashing
- [MySQL Connector/Python](https://dev.mysql.com/doc/connector-python/en/): database driver
- [pytest](https://docs.pytest.org/): tests
- [Real Python: Python SQL libraries](https://realpython.com/python-sql-libraries/), cited in `models/users.py`
- CS 174 lecture slides, cited in code comments as CS174-xx
