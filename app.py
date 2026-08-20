from flask import Flask, render_template, request, redirect, session
import sqlite3

app = Flask(__name__)
app.secret_key = "smart_library_secret"


def get_db():
    conn = sqlite3.connect("library.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            author TEXT,
            category TEXT,
            available INTEGER DEFAULT 1
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS issued_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            book_id INTEGER,
            issue_date TEXT,
            return_date TEXT
        )
    """)

    # Default admin
    try:
        conn.execute(
            "INSERT INTO users (username,password,role) VALUES (?,?,?)",
            ("admin", "admin123", "admin")
        )
    except sqlite3.IntegrityError:
        pass

    # Sample books
    count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]

    if count == 0:
        books = [
            ("Python Programming", "Mark Lutz", "Programming"),
            ("Data Science", "John Smith", "Data Science"),
            ("Artificial Intelligence", "Stuart Russell", "AI"),
            ("Database Management", "Raghu Ramakrishnan", "Database"),
            ("Cloud Computing", "Thomas Erl", "Cloud")
        ]

        conn.executemany(
            "INSERT INTO books (title,author,category) VALUES (?,?,?)",
            books
        )

    conn.commit()
    conn.close()


@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()

        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        ).fetchone()

        conn.close()

        if user:
            session["username"] = user["username"]
            session["role"] = user["role"]

            return redirect("/dashboard")

        return render_template(
            "login.html",
            error="Invalid username or password"
        )

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():

    if "username" not in session:
        return redirect("/")

    conn = get_db()

    total_books = conn.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    available_books = conn.execute(
        "SELECT COUNT(*) FROM books WHERE available=1"
    ).fetchone()[0]

    issued_books = conn.execute(
        "SELECT COUNT(*) FROM issued_books WHERE return_date IS NULL"
    ).fetchone()[0]

    total_users = conn.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "dashboard.html",
        total_books=total_books,
        available_books=available_books,
        issued_books=issued_books,
        total_users=total_users
    )


@app.route("/books", methods=["GET", "POST"])
def books():

    conn = get_db()

    if request.method == "POST":

        title = request.form["title"]
        author = request.form["author"]
        category = request.form["category"]

        conn.execute(
            "INSERT INTO books (title,author,category) VALUES (?,?,?)",
            (title, author, category)
        )

        conn.commit()

    books = conn.execute(
        "SELECT * FROM books"
    ).fetchall()

    conn.close()

    return render_template("books.html", books=books)


@app.route("/search")
def search():

    keyword = request.args.get("keyword", "")

    conn = get_db()

    books = conn.execute(
        """
        SELECT * FROM books
        WHERE title LIKE ?
        OR author LIKE ?
        OR category LIKE ?
        """,
        (
            "%" + keyword + "%",
            "%" + keyword + "%",
            "%" + keyword + "%"
        )
    ).fetchall()

    conn.close()

    return render_template(
        "search.html",
        books=books,
        keyword=keyword
    )


@app.route("/issue", methods=["GET", "POST"])
def issue():

    conn = get_db()

    if request.method == "POST":

        username = session["username"]
        book_id = request.form["book_id"]

        book = conn.execute(
            "SELECT * FROM books WHERE id=? AND available=1",
            (book_id,)
        ).fetchone()

        if book:

            conn.execute(
                """
                INSERT INTO issued_books
                (username,book_id,issue_date)
                VALUES (?,?,datetime('now'))
                """,
                (username, book_id)
            )

            conn.execute(
                "UPDATE books SET available=0 WHERE id=?",
                (book_id,)
            )

            conn.commit()

    issued = conn.execute(
        """
        SELECT issued_books.*, books.title
        FROM issued_books
        JOIN books ON issued_books.book_id = books.id
        WHERE issued_books.username=?
        AND issued_books.return_date IS NULL
        """,
        (session["username"],)
    ).fetchall()

    books = conn.execute(
        "SELECT * FROM books WHERE available=1"
    ).fetchall()

    conn.close()

    return render_template(
        "issue_return.html",
        books=books,
        issued=issued
    )


@app.route("/return/<int:issue_id>")
def return_book(issue_id):

    conn = get_db()

    record = conn.execute(
        "SELECT book_id FROM issued_books WHERE id=?",
        (issue_id,)
    ).fetchone()

    if record:

        conn.execute(
            """
            UPDATE issued_books
            SET return_date=datetime('now')
            WHERE id=?
            """,
            (issue_id,)
        )

        conn.execute(
            "UPDATE books SET available=1 WHERE id=?",
            (record["book_id"],)
        )

        conn.commit()

    conn.close()

    return redirect("/issue")


@app.route("/recommendations")
def recommendations():

    conn = get_db()

    books = conn.execute(
        """
        SELECT * FROM books
        WHERE category IN
        ('AI','Programming','Data Science')
        """
    ).fetchall()

    conn.close()

    return render_template(
        "recommendations.html",
        books=books
    )


@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


if __name__ == "__main__":
    create_database()
    app.run(debug=True)