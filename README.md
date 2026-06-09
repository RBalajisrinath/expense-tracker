# Trip Expense Tracker

This is a backend service for groups to track shared trip expenses and calculate who owes whom.

I built this using Flask and SQLite. Everything is in one file, no ORM, just raw SQL.

## Setup Instructions

First install the dependencies:

```
py -m pip install -r requirements.txt
```

Then run the server:

```
py -m flask --app app run
```

Open http://127.0.0.1:5000 in your browser to see the available endpoints.

To run tests:

```
py -m pytest tests/ -v
```

## Architecture Overview

The whole application is in one file called app.py. I used Flask because it is simple and I know it. SQLite stores all the data in a file called expenses.db which gets created automatically when you run the app.

There is no separate layers like controllers or services. Each API endpoint is a function that talks to the database directly. The balance calculation runs every time someone requests it instead of storing it somewhere. This way the data is always fresh.

When the app starts it checks if the tables exist and creates them if they dont.

## API Documentation

### Part 1 — User Management

**POST /users** — Create a new person

Request:
```json
{"name": "Mohit"}
```

Response (201):
```json
{"id": 1, "name": "Mohit"}
```

If the name already exists you get a 400 error.

**GET /users** — List all people

Response (200):
```json
[{"id": 1, "name": "Mohit"}, {"id": 2, "name": "Rahul"}]
```

### Part 2 — Group Management

**POST /groups** — Create a new trip group

Request:
```json
{"name": "Goa Trip"}
```

Response (201):
```json
{"id": 1, "name": "Goa Trip"}
```

**POST /groups/{id}/members** — Add someone to a group by putting group id in the URL

Request:
```json
{"user_id": 2}
```

Response (201):
```json
{"message": "Member added"}
```

**POST /groups/members** — Add someone to a group by putting both ids in the body

Request:
```json
{"group_id": 1, "user_id": 2}
```

Response (201):
```json
{"message": "Member added"}
```

**GET /groups/{id}/members** — See who is in a group

Response (200):
```json
[{"id": 1, "name": "Mohit"}, {"id": 2, "name": "Rahul"}]
```

**GET /groups** — See all groups with how many members each has

Response (200):
```json
[{"id": 1, "name": "Goa Trip", "member_count": 3}]
```

### Part 3 — Expense Management

**POST /expenses** — Log an expense

Request:
```json
{"group_id": 1, "paid_by": 1, "amount": 1200, "description": "Dinner"}
```

You can also add a category:
```json
{"group_id": 1, "paid_by": 1, "amount": 500, "description": "Taxi", "category": "Travel"}
```

Response (201) includes all fields of the saved expense.

Validation rules:
- Amount must be greater than 0
- Group must exist
- The person who paid must be a member of the group
- Split is always equal between all members of the group

**GET /groups/{id}/expenses** — See all expenses for a group

Response (200):
```json
[{"description": "Dinner", "amount": 1200, "paid_by": "Mohit"}]
```

### Part 4 — Balance Calculation

**GET /balances?group_id=1** — See who owes whom

Response (200):
```json
{"Rahul": {"owes": {"Mohit": 400}}, "Ankit": {"owes": {"Mohit": 400}}}
```

### Extra — Monthly Summary

**GET /summary/1** — Monthly spending breakdown for a person

Response (200):
```json
{"summaries": [{"month": "2026-06", "total_spent": 2500.0, "expense_count": 2, "category_breakdown": {"Food": 2000.0, "Travel": 500.0}}]}
```

## Database Design

There are 4 tables in the database:

**users** — Each row has an id (primary key), name (must be unique), and created_at timestamp.

**groups** — Each row has an id (primary key), name, and created_at timestamp.

**group_members** — This table connects users to groups. It has an id, group_id (foreign key to groups), and user_id (foreign key to users). This is a many-to-many relationship. One person can be in many groups and one group has many people.

**expenses** — Records each payment. Has id, group_id (foreign key), paid_by (foreign key to users), amount, description, category (default is General), and created_at.

I used SQLite so no separate database server is needed. Foreign keys are defined in the create table statements but SQLite does not enforce them by default so I do validation in the code instead.

## How Balances Work

For every expense I divide the amount by the number of members in the group. That gives the share per person.

If you paid more than your share you become a creditor. If you paid less you become a debtor. Then I match debtors to creditors to show who should pay whom.

Example with 3 friends:

- Mohit pays Rs 1200 for dinner
- 1200 / 3 = 400 per person
- Mohit paid 1200, his share is 400, so others owe him 800 total
- Rahul and Ankit each paid 0, their share is 400 each
- Result: Rahul owes Mohit 400, Ankit owes Mohit 400

## Extra Feature — Monthly Spending Summary

I added the GET /summary/{user_id} endpoint as my extra feature.

**Why I chose this:** When I go on trips with friends I always want to know where my money went. Like did I spend more on food or travel. The regular expense list just shows all expenses in a flat list and you cant see patterns.

**What problem it solves:** It groups spending by month and category. So you can see in June you spent Rs 2000 on Food and Rs 500 on Travel. This helps with planning for the next trip.

**Design decisions:** I used the created_at timestamp from the expense table and took the first 7 characters to get the year and month. Categories are stored as free text on each expense. Each month has a category breakdown inside it so you can drill down.

**Tradeoffs:** The summary shows what the person paid, not their share. So if Mohit paid Rs 2000 for a group dinner the summary shows Rs 2000 under Mohit even though his actual share was only Rs 667. I thought about calculating per-person share but it would make the code more confusing and the feature harder to understand. Keeping it simple for now.

## Assumptions

- Names must be unique. Two people cannot have the same name.
- The person paying must be added to the group before logging an expense.
- Amount must be greater than 0.
- Everyone splits equally. No custom splits yet.
- No login or authentication. Anyone can access any group.

## Design Decisions

**Why Flask:** I know Flask better than Django or FastAPI. It is simple and has less boilerplate.

**Why SQLite:** No setup required. No installing database servers. Just a file. Good enough for a trip expense tracker.

**Why raw SQL:** There are only 4 tables. An ORM would add unnecessary complexity.

**Why one file:** The whole application is about 300 lines. Splitting into multiple files would be overkill.

**Why calculate balances on the fly:** If I stored them they could become stale when new expenses are added. Calculating on every request guarantees fresh data.

## Improvements I Would Make With More Time

- User authentication so people only see their own groups
- Support for custom splits like percentages or unequal shares
- Track when someone actually pays back what they owe
- Docker setup for easy deployment
- Export expenses to CSV or PDF
- Pagination for groups with lots of expenses
- Use PostgreSQL for production since it handles concurrent requests better
- Better error messages with proper HTTP status codes everywhere
