"""Recipe Box API — BE104 course skeleton.

A working Flask + SQLite CRUD API for recipes. It stores data perfectly —
and it trusts everyone. There is no authentication and no authorization yet.
That is the point: you will add both, lesson by lesson, in Units 2 and 3.
"""

from datetime import datetime, timedelta
import os
import sqlite3
from flask import g, request, jsonify
from flask import Flask, g, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash

import jwt                      # PyJWT
from dotenv import load_dotenv  # load environment variables from .env

# Load environment variables from .env (if present)
load_dotenv()

def token_required(route_fn):
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "missing or invalid authorization header"}), 401

        token = auth_header.split(" ", 1)[1].strip()

        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "token expired, please log in again"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "invalid token"}), 401

        # store what routes need
        g.current_user = {
            "id": payload["sub"],
            "role": payload["role"],
        }

        return route_fn(*args, **kwargs)

    # Optional: keep route name for debugging / Flask
    wrapper.__name__ = route_fn.__name__
    return wrapper


# Get JWT secret from environment
JWT_SECRET = os.getenv("JWT_SECRET")

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET is not set. Define it in your environment or .env file.")

DATABASE = "recipes.db"

app = Flask(__name__)


def hash_password(plain_password: str) -> str:
    return generate_password_hash(plain_password, method="pbkdf2:sha256")


def verify_password(stored_hash: str, candidate_password: str) -> bool:
    return check_password_hash(stored_hash, candidate_password)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


@app.get("/")
def hello():
    return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})


@app.get("/recipes")
def list_recipes():
    rows = get_db().execute("SELECT * FROM recipes ORDER BY id").fetchall()
    return jsonify([recipe_to_dict(r) for r in rows])


@app.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    row = get_db().execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "recipe not found"}), 404
    return jsonify(recipe_to_dict(row))


# ---------- AUTH HELPERS FOR THIS LESSON ----------

def require_auth():
    """Read and verify bearer token. Return payload or (response, status)."""
    auth_header = request.headers.get("Authorization", "")

    print("DEBUG Authorization header:", repr(auth_header))  # ADD THIS LINE

    if not auth_header.startswith("Bearer "):
        return jsonify({"error": "missing or invalid authorization header"}), 401

    token = auth_header.split(" ", 1)[1].strip()

    print("DEBUG Raw token length:", len(token))            # ADD THIS LINE
    # Optional: don't print the whole token, just first few chars
    print("DEBUG Token starts with:", token[:20])           # ADD THIS LINE

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        print("DEBUG Decoded payload:", payload)            # ADD THIS LINE
    except jwt.ExpiredSignatureError:
        print("DEBUG Expired token")                        # ADD THIS LINE
        return jsonify({"error": "token expired, please log in again"}), 401
    except jwt.InvalidTokenError as e:
        print("DEBUG Invalid token error:", repr(e))        # ADD THIS LINE
        return jsonify({"error": "invalid token"}), 401

    # Token is valid, return payload for caller to use
    return payload, 200


# ---------- WRITE ROUTES (PROTECTED) ----------

@app.post("/recipes")
@token_required
def create_recipe():
    user = g.current_user
    user_id = user["id"]
    role = user["role"]
    # auth_result is payload, e.g. auth_result["sub"] if you need it later



    data = request.get_json(silent=True)
    if not data or not data.get("title") or not data.get("ingredients"):
        return jsonify({"error": "title and ingredients are required"}), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO recipes (title, ingredients, instructions, is_public, owner_id)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                data["title"],
                data["ingredients"],
                data.get("instructions", ""),
                1 if data.get("is_public", True) else 0,
                user_id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201

@app.patch("/recipes/<int:recipe_id>")
@token_required
def update_recipe(recipe_id):
    user = g.current_user
    user_id = user["id"]
    role = user["role"]
   
    db = get_db()

    # Load the recipe first to check ownership
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()

    if row is None:
        return jsonify({"error": "recipe not found"}), 404

    if role != "admin" and row["owner_id"] != user_id:
        return jsonify({"error": "forbidden: you do not own this recipe"}), 403

    # At this point, the user owns the recipe, so updates are allowed
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "a JSON body is required"}), 400

    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            fields.append(f"{column} = ?")
            values.append(data[column])
    if "is_public" in data:
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)

    if not fields:
        return jsonify({"error": "nothing to update"}), 400

    values.append(recipe_id)

    try:
        cur = db.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?", values
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "a recipe with that title already exists"}), 409

    # By now we know the recipe exists and is owned by this user
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    return jsonify(recipe_to_dict(row))


@app.delete("/recipes/<int:recipe_id>")
@token_required
def delete_recipe(recipe_id):
    user = g.current_user
    user_id = user["id"]
    role = user["role"]

    db = get_db()

    # Look up the recipe first to check ownership
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()

    if row is None:
        return jsonify({"error": "recipe not found"}), 404

    if role != "admin" and row["owner_id"] != user_id:
        return jsonify({"error": "forbidden: you do not own this recipe"}), 403

    # Now it's safe to delete
    cur = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()

    return "", 204


# ---------- AUTH ROUTES ----------

@app.post("/register")
def register():
    data = request.get_json() or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"error": "username, email, and password are required"}), 400

    password_hash = hash_password(password)

    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (username, email, password_hash),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "username or email already exists"}), 409

    new_id = cursor.lastrowid

    return jsonify({
        "id": new_id,
        "username": username,
        "email": email,
    }), 201


@app.post("/login")
def login():
    data = request.get_json() or {}

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    db = get_db()

    row = db.execute(
        "SELECT id, username, password_hash, role FROM users WHERE username = ?",
        (username,),
    ).fetchone()

    if row is None or not check_password_hash(row["password_hash"], password):
        return jsonify({"error": "invalid credentials"}), 401

    payload = {
        "sub": str(row["id"]),
        "username": row["username"],
        "role": row["role"],
        "exp": datetime.utcnow() + timedelta(hours=1),
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

    return jsonify({
        "id": row["id"],
        "username": row["username"],
        "role": row["role"],
        "token": token,
    }), 200



if __name__ == "__main__":
    app.run(debug=True)