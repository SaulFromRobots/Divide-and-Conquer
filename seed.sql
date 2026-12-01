-- seed.sql: demo data for the demo and for testing by hand (guide 4.1 to 4.3).
--
-- Load it into an empty version 2 database, right after schema.sql.
-- Your own database: python reset_db.py (it rebuilds dac_dev from schema.sql and this file).
-- The shared database (only from an approved IP), from the repo folder:
--   /opt/homebrew/opt/mysql-client@8.4/bin/mysql -h robertnicholson.info -u TEAM_USER -p TEAM_DB < seed.sql
--   (the user and the database name are in the pinned message in our group chat)
--
-- Demo logins. These passwords are only for these demo accounts.
--   Alice / demo-alice
--   Bob   / demo-bob
--   Carol / demo-carol
--
-- The hashes were made with werkzeug.security.generate_password_hash, the same
-- function users_new uses, so user_login checks them with check_password_hash.
--
-- Every ID is found by name or with LAST_INSERT_ID(), never typed in, so the
-- seed also works when people signed up before it ran.
-- It is one transaction: if a line fails, nothing is saved. A second run stops
-- at the first INSERT, because the names are UNIQUE, and adds nothing.
--
-- Never put a semicolon in a comment or a string in this file. reset_db.py and
-- the tests split it at every semicolon, like tests/conftest.py does with schema.sql.

START TRANSACTION;

INSERT INTO Users (Name, Email, HashedPass, Color) VALUES
  ('Alice', 'alice@example.com', 'scrypt:32768:8:1$mV6XHgnQUw0cFu48$603ad4fa4de90cdc3cdf6d92a095f1938f863a7228216a1019897c4a32fd2cadcf20027b5f33804aa493dde449e48779ed34ed44ecbea756750b24db0558aa21', '1f77b4'),
  ('Bob', 'bob@example.com', 'scrypt:32768:8:1$PGlr0qcexrGPAUlA$c5e933c9c2864b5a29fe9627d8b893b3dcfa76dbb522bd2cbd0e6d98268aaff2e440ff5fd28876d5dfbad85e6cfba4c3c3e748fc68410e3cbc2d4b3140818029', 'ff7f0e'),
  ('Carol', 'carol@example.com', 'scrypt:32768:8:1$FSFUQnfYfHwf8bKb$4602ea12ce383ce9187b5195913049adc98149562bbf843e387268726ccdaf71c30ec079e395635a5c1a9e8bfba0d02c2fab387fa685cdc377cbb29029129a09', '2ca02c');

SET @alice = (SELECT ID FROM Users WHERE Name = 'Alice');
SET @bob = (SELECT ID FROM Users WHERE Name = 'Bob');
SET @carol = (SELECT ID FROM Users WHERE Name = 'Carol');

INSERT INTO Lists (Name) VALUES ('Groceries');
SET @groceries = LAST_INSERT_ID();
INSERT INTO Lists (Name) VALUES ('Team project');
SET @project = LAST_INSERT_ID();
INSERT INTO Lists (Name) VALUES ('Weekend');
SET @weekend = LAST_INSERT_ID();

-- Groceries is shared: Alice is the owner, and Bob is a collaborator.
-- Team project has two owners and one collaborator.
-- Weekend is only Carol's, so Alice and Bob can't open it.
INSERT INTO ListMembers (ListID, UserID, Role) VALUES
  (@groceries, @alice, 'Owner'),
  (@groceries, @bob, 'Colab'),
  (@project, @bob, 'Owner'),
  (@project, @carol, 'Owner'),
  (@project, @alice, 'Colab'),
  (@weekend, @carol, 'Owner');

-- Tasks in all three states, some assigned and some not.
-- Every assignee is a member of that task's list.
INSERT INTO Items (ListID, Text, Assignee, State, OrderPlacement) VALUES
  (@groceries, 'Milk', NULL, 'No progress', 1),
  (@groceries, 'Eggs', @bob, 'In progress', 2),
  (@groceries, 'Bread', @alice, 'Done', 3),
  (@project, 'Write the README', @carol, 'In progress', 1),
  (@project, 'Add the demo data', @bob, 'Done', 2),
  (@project, 'Practice the demo', NULL, 'No progress', 3),
  (@weekend, 'Laundry', @carol, 'Done', 1),
  (@weekend, 'Plan a hike', NULL, 'No progress', 2);

COMMIT;
