from flask import Flask, request, jsonify
import sqlite3

app = Flask(__name__)

DB_FILE = "expenses.db"


@app.route("/")
def home():
    return jsonify({
        "app": "Trip Expense Tracker",
        "endpoints": [
            "POST /users", "GET /users",
            "POST /groups", "GET /groups",
            "POST /groups/members", "POST /groups/{id}/members", "GET /groups/{id}/members",
            "POST /expenses", "GET /groups/{id}/expenses",
            "GET /balances?group_id={id}",
            "GET /summary/{user_id}"
        ]
    })


def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db()
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    c.execute("CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    c.execute("CREATE TABLE IF NOT EXISTS group_members (id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL, user_id INTEGER NOT NULL, FOREIGN KEY (group_id) REFERENCES groups(id), FOREIGN KEY (user_id) REFERENCES users(id))")
    c.execute("CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL, paid_by INTEGER NOT NULL, amount REAL NOT NULL, description TEXT NOT NULL, category TEXT DEFAULT 'General', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (group_id) REFERENCES groups(id), FOREIGN KEY (paid_by) REFERENCES users(id))")
    conn.commit()
    conn.close()


@app.route("/users", methods=["POST"])
def create_user():
    data = request.get_json()
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE name = ?", (name,))
    exists = c.fetchone()
    if exists:
        conn.close()
        return jsonify({"error": "User '" + name + "' already exists"}), 400
    c.execute("INSERT INTO users (name) VALUES (?)", (name,))
    conn.commit()
    user_id = c.lastrowid
    conn.close()
    return jsonify({"id": user_id, "name": name}), 201


@app.route("/users", methods=["GET"])
def get_users():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users ORDER BY id")
    rows = c.fetchall()
    users = []
    for row in rows:
        users.append(dict(row))
    conn.close()
    return jsonify(users)


@app.route("/groups", methods=["POST"])
def create_group():
    data = request.get_json()
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Group name is required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("INSERT INTO groups (name) VALUES (?)", (name,))
    conn.commit()
    group_id = c.lastrowid
    conn.close()
    return jsonify({"id": group_id, "name": name}), 201


@app.route("/groups", methods=["GET"])
def get_groups():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM groups ORDER BY id")
    rows = c.fetchall()
    groups = []
    for row in rows:
        g = dict(row)
        c.execute("SELECT COUNT(*) as cnt FROM group_members WHERE group_id = ?", (g["id"],))
        count_row = c.fetchone()
        g["member_count"] = count_row["cnt"]
        groups.append(g)
    conn.close()
    return jsonify(groups)


@app.route("/groups/<int:gid>/members", methods=["POST"])
def add_member(gid):
    data = request.get_json()
    uid = data.get("user_id")
    if not uid:
        return jsonify({"error": "user_id is required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM groups WHERE id = ?", (gid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    c.execute("SELECT id FROM users WHERE id = ?", (uid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "User not found"}), 404
    c.execute("SELECT id FROM group_members WHERE group_id = ? AND user_id = ?", (gid, uid))
    if c.fetchone():
        conn.close()
        return jsonify({"error": "User is already a member"}), 400
    c.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)", (gid, uid))
    conn.commit()
    conn.close()
    return jsonify({"message": "Member added"}), 201


@app.route("/groups/members", methods=["POST"])
def add_member_body():
    data = request.get_json()
    gid = data.get("group_id")
    uid = data.get("user_id")
    if not gid or not uid:
        return jsonify({"error": "group_id and user_id are required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM groups WHERE id = ?", (gid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    c.execute("SELECT id FROM users WHERE id = ?", (uid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "User not found"}), 404
    c.execute("SELECT id FROM group_members WHERE group_id = ? AND user_id = ?", (gid, uid))
    if c.fetchone():
        conn.close()
        return jsonify({"error": "User is already a member"}), 400
    c.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)", (gid, uid))
    conn.commit()
    conn.close()
    return jsonify({"message": "Member added"}), 201


@app.route("/groups/<int:gid>/members", methods=["GET"])
def get_members(gid):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM groups WHERE id = ?", (gid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    c.execute("SELECT users.id, users.name FROM users JOIN group_members ON users.id = group_members.user_id WHERE group_members.group_id = ?", (gid,))
    rows = c.fetchall()
    members = []
    for row in rows:
        members.append(dict(row))
    conn.close()
    return jsonify(members)


@app.route("/expenses", methods=["POST"])
def add_expense():
    data = request.get_json()
    gid = data.get("group_id")
    paid_by = data.get("paid_by")
    amount = data.get("amount")
    desc = data.get("description", "").strip()
    cat = data.get("category", "General")
    if not amount or amount <= 0:
        return jsonify({"error": "Amount must be greater than 0"}), 400
    if not desc:
        return jsonify({"error": "Description is required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM groups WHERE id = ?", (gid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    c.execute("SELECT id FROM users WHERE id = ?", (paid_by,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Payer not found"}), 404
    c.execute("SELECT id FROM group_members WHERE group_id = ? AND user_id = ?", (gid, paid_by))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Payer is not a member of this group"}), 400
    c.execute("INSERT INTO expenses (group_id, paid_by, amount, description, category) VALUES (?, ?, ?, ?, ?)", (gid, paid_by, amount, desc, cat))
    conn.commit()
    eid = c.lastrowid
    c.execute("SELECT expenses.*, users.name as paid_by_name FROM expenses JOIN users ON expenses.paid_by = users.id WHERE expenses.id = ?", (eid,))
    expense = dict(c.fetchone())
    conn.close()
    return jsonify(expense), 201


@app.route("/groups/<int:gid>/expenses", methods=["GET"])
def get_expenses(gid):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM groups WHERE id = ?", (gid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "Group not found"}), 404
    c.execute("SELECT expenses.description, expenses.amount, users.name as paid_by FROM expenses JOIN users ON expenses.paid_by = users.id WHERE expenses.group_id = ? ORDER BY expenses.created_at DESC", (gid,))
    rows = c.fetchall()
    expenses = []
    for row in rows:
        expenses.append(dict(row))
    conn.close()
    return jsonify(expenses)


@app.route("/balances", methods=["GET"])
def get_balances():
    gid = request.args.get("group_id", type=int)
    if not gid:
        return jsonify({"error": "group_id is required"}), 400
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT users.id, users.name FROM users JOIN group_members ON users.id = group_members.user_id WHERE group_members.group_id = ?", (gid,))
    rows = c.fetchall()
    members = []
    for row in rows:
        members.append(dict(row))
    if not members:
        conn.close()
        return jsonify({"error": "Group has no members"}), 404
    count = len(members)
    c.execute("SELECT * FROM expenses WHERE group_id = ?", (gid,))
    rows = c.fetchall()
    expenses = []
    for row in rows:
        expenses.append(dict(row))
    balances = {}
    for m in members:
        balances[m["id"]] = 0.0
    for e in expenses:
        share = e["amount"] / count
        for m in members:
            if m["id"] == e["paid_by"]:
                balances[m["id"]] = balances[m["id"]] + (e["amount"] - share)
            else:
                balances[m["id"]] = balances[m["id"]] - share
    debtors = []
    creditors = []
    for m in members:
        bal = round(balances[m["id"]], 2)
        if bal < 0:
            debtors.append({"name": m["name"], "amount": abs(bal)})
        elif bal > 0:
            creditors.append({"name": m["name"], "amount": bal})
    creditors.sort(key=lambda x: x["amount"], reverse=True)
    result = {}
    for d in debtors:
        rem = d["amount"]
        for cr in creditors:
            if rem <= 0:
                break
            if cr["amount"] <= 0:
                continue
            pay = min(rem, cr["amount"])
            if d["name"] not in result:
                result[d["name"]] = {"owes": {}}
            result[d["name"]]["owes"][cr["name"]] = round(pay, 2)
            rem = rem - pay
            cr["amount"] = cr["amount"] - pay
    conn.close()
    return jsonify(result)


@app.route("/summary/<int:uid>", methods=["GET"])
def monthly_summary(uid):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE id = ?", (uid,))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "User not found"}), 404
    c.execute("SELECT group_id FROM group_members WHERE user_id = ?", (uid,))
    rows = c.fetchall()
    gids = []
    for row in rows:
        gids.append(row["group_id"])
    if not gids:
        conn.close()
        return jsonify({"summaries": []})
    placeholders = ""
    for i in range(len(gids)):
        if i > 0:
            placeholders = placeholders + ","
        placeholders = placeholders + "?"
    sql = "SELECT * FROM expenses WHERE paid_by = ? AND group_id IN (" + placeholders + ") ORDER BY created_at"
    params = [uid]
    for g in gids:
        params.append(g)
    c.execute(sql, params)
    rows = c.fetchall()
    expenses = []
    for row in rows:
        expenses.append(dict(row))
    conn.close()
    monthly = {}
    for e in expenses:
        month = e["created_at"][:7]
        if month not in monthly:
            monthly[month] = {"month": month, "total_spent": 0, "expense_count": 0, "category_breakdown": {}}
        monthly[month]["total_spent"] = monthly[month]["total_spent"] + e["amount"]
        monthly[month]["expense_count"] = monthly[month]["expense_count"] + 1
        cat = e["category"]
        if cat not in monthly[month]["category_breakdown"]:
            monthly[month]["category_breakdown"][cat] = 0
        monthly[month]["category_breakdown"][cat] = monthly[month]["category_breakdown"][cat] + e["amount"]
    for m in monthly.values():
        m["total_spent"] = round(m["total_spent"], 2)
        for cat in m["category_breakdown"]:
            m["category_breakdown"][cat] = round(m["category_breakdown"][cat], 2)
    summaries_list = []
    for m in monthly.values():
        summaries_list.append(m)
    summaries_list.sort(key=lambda x: x["month"], reverse=True)
    return jsonify({"summaries": summaries_list})


create_tables()

if __name__ == "__main__":
    print("-" * 40)
    print("Trip Expense Tracker started")
    print("Go to http://127.0.0.1:5000")
    print("-" * 40)
    app.run(debug=True)
