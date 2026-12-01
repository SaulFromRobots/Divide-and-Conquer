"""Rebuild your own database from nothing: drop it, run schema.sql, then seed.sql.

Run it from the repo folder, with the virtual environment on:
	python reset_db.py

It reads auth.json and refuses to run unless the database is dac_dev or
dac_test on this computer, so it can never touch the shared database
(guide 4.2). It deletes everything in that database first.
"""
import json
import pathlib

import mysql.connector

ROOT = pathlib.Path(__file__).resolve().parent
SAFE_DATABASES = ("dac_dev", "dac_test")
LOCAL_HOSTS = ("localhost", "127.0.0.1")


def check_safe(settings):
	"""Stop unless the settings point to a development or test database on this computer."""
	if settings.get("host") not in LOCAL_HOSTS:
		raise SystemExit(f"Refusing to reset: the host {settings.get('host')!r} isn't this computer.")
	if settings.get("database") not in SAFE_DATABASES:
		raise SystemExit(f"Refusing to reset: {settings.get('database')!r} isn't dac_dev or dac_test.")


def sql_statements(path):
	"""The statements in a .sql file, without the -- comment lines.

	It splits at every semicolon, like tests/conftest.py, so schema.sql and
	seed.sql never have a semicolon in a comment or a string.
	"""
	lines = [line for line in path.read_text().splitlines()
		if not line.strip().startswith("--")]
	return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def reset(settings):
	"""Drop the database, create it again, and run schema.sql and seed.sql in it."""
	check_safe(settings)
	name = settings["database"]
	server = {key: value for key, value in settings.items() if key != "database"}
	cxn = mysql.connector.connect(**server)
	try:
		cursor = cxn.cursor()
		# check_safe allowed only dac_dev or dac_test, so name is never user input.
		cursor.execute(f"DROP DATABASE IF EXISTS `{name}`")
		cursor.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
		cursor.execute(f"USE `{name}`")
		for statement in sql_statements(ROOT / "schema.sql") + sql_statements(ROOT / "seed.sql"):
			cursor.execute(statement)
		cxn.commit()
	finally:
		cxn.close()


def main():
	with open(ROOT / "auth.json") as authfile:
		settings = json.load(authfile)
	reset(settings)
	print(f"Done: {settings['database']} has the tables from schema.sql and the demo data from seed.sql.")
	print("Demo logins: Alice / demo-alice, Bob / demo-bob, Carol / demo-carol")


if __name__ == "__main__":
	main()
