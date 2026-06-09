import pytest
import os
import tempfile
import json
import app as myapp


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    monkeypatch.setattr(myapp, "DB_FILE", db_path)
    myapp.create_tables()
    yield
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client():
    myapp.app.config["TESTING"] = True
    with myapp.app.test_client() as c:
        yield c


def post_json(client, url, data):
    return client.post(url, data=json.dumps(data), content_type="application/json")


class TestUserManagement:

    def test_create_user(self, client):
        r = post_json(client, "/users", {"name": "Mohit"})
        assert r.status_code == 201
        d = json.loads(r.data)
        assert d["name"] == "Mohit"
        assert "id" in d

    def test_duplicate_user_fails(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        r = post_json(client, "/users", {"name": "Mohit"})
        assert r.status_code == 400

    def test_list_users(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/users", {"name": "Rahul"})
        r = client.get("/users")
        data = json.loads(r.data)
        assert len(data) == 2


class TestGroupManagement:

    def test_create_group(self, client):
        r = post_json(client, "/groups", {"name": "Goa Trip"})
        assert r.status_code == 201
        d = json.loads(r.data)
        assert d["name"] == "Goa Trip"
        assert "id" in d

    def test_add_member(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/groups", {"name": "Goa Trip"})
        r = post_json(client, "/groups/1/members", {"user_id": 1})
        assert r.status_code == 201

    def test_add_member_via_body(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/groups", {"name": "Goa Trip"})
        r = post_json(client, "/groups/members", {"group_id": 1, "user_id": 1})
        assert r.status_code == 201

    def test_add_invalid_user_fails(self, client):
        post_json(client, "/groups", {"name": "Goa Trip"})
        r = post_json(client, "/groups/1/members", {"user_id": 999})
        assert r.status_code == 404

    def test_list_members(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/users", {"name": "Rahul"})
        post_json(client, "/groups", {"name": "Goa Trip"})
        post_json(client, "/groups/1/members", {"user_id": 1})
        post_json(client, "/groups/1/members", {"user_id": 2})
        r = client.get("/groups/1/members")
        data = json.loads(r.data)
        assert len(data) == 2


class TestExpenseCreation:

    def make_users_and_group(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/users", {"name": "Rahul"})
        post_json(client, "/groups", {"name": "Goa Trip"})
        post_json(client, "/groups/1/members", {"user_id": 1})
        post_json(client, "/groups/1/members", {"user_id": 2})

    def test_add_valid_expense(self, client):
        self.make_users_and_group(client)
        r = post_json(client, "/expenses", {"group_id": 1, "paid_by": 1, "amount": 1200, "description": "Dinner"})
        assert r.status_code == 201
        d = json.loads(r.data)
        assert d["paid_by_name"] == "Mohit"
        assert d["amount"] == 1200

    def test_zero_amount_fails(self, client):
        self.make_users_and_group(client)
        r = post_json(client, "/expenses", {"group_id": 1, "paid_by": 1, "amount": 0, "description": "Free"})
        assert r.status_code == 400

    def test_invalid_group_fails(self, client):
        r = post_json(client, "/expenses", {"group_id": 999, "paid_by": 1, "amount": 100, "description": "Dinner"})
        assert r.status_code == 404

    def test_payer_not_in_group_fails(self, client):
        post_json(client, "/users", {"name": "Mohit"})
        post_json(client, "/users", {"name": "Ankit"})
        post_json(client, "/groups", {"name": "Goa Trip"})
        post_json(client, "/groups/1/members", {"user_id": 1})
        r = post_json(client, "/expenses", {"group_id": 1, "paid_by": 2, "amount": 100, "description": "Dinner"})
        assert r.status_code == 400

    def test_list_expenses(self, client):
        self.make_users_and_group(client)
        post_json(client, "/expenses", {"group_id": 1, "paid_by": 1, "amount": 1200, "description": "Dinner"})
        r = client.get("/groups/1/expenses")
        data = json.loads(r.data)
        assert len(data) == 1
        assert data[0]["description"] == "Dinner"


class TestBalances:

    def make_three_users_and_group(self, client):
        names = ["Mohit", "Rahul", "Ankit"]
        for name in names:
            post_json(client, "/users", {"name": name})
        post_json(client, "/groups", {"name": "Goa Trip"})
        for uid in [1, 2, 3]:
            post_json(client, "/groups/1/members", {"user_id": uid})

    def test_one_expense(self, client):
        self.make_three_users_and_group(client)
        post_json(client, "/expenses", {"group_id": 1, "paid_by": 1, "amount": 1200, "description": "Dinner"})
        r = client.get("/balances?group_id=1")
        d = json.loads(r.data)
        assert d["Rahul"]["owes"]["Mohit"] == 400
        assert d["Ankit"]["owes"]["Mohit"] == 400

    def test_multiple_expenses(self, client):
        self.make_three_users_and_group(client)
        post_json(client, "/expenses", {"group_id": 1, "paid_by": 1, "amount": 900, "description": "Hotel"})
        post_json(client, "/expenses", {"group_id": 1, "paid_by": 2, "amount": 600, "description": "Taxi"})
        r = client.get("/balances?group_id=1")
        d = json.loads(r.data)
        assert d["Ankit"]["owes"]["Mohit"] == 400
        assert d["Ankit"]["owes"]["Rahul"] == 100

    def test_all_settled(self, client):
        self.make_three_users_and_group(client)
        for uid in [1, 2, 3]:
            post_json(client, "/expenses", {"group_id": 1, "paid_by": uid, "amount": 300, "description": "Meal"})
        r = client.get("/balances?group_id=1")
        data = json.loads(r.data)
        assert data == {}
