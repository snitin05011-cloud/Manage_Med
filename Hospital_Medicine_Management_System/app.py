from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, DuplicateKeyError
from bson.son import SON
import os

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-development-key")

# Change this URI only if your MongoDB server uses a different host or port.
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
db = client["HospitalDB"]
medicines = db["medicines"]

# medicine_id is the user-facing unique ID for every medicine.
medicines.create_index([("medicine_id", ASCENDING)], unique=True)


def read_medicine_form():
    """Read and validate common medicine fields from an HTML form."""
    medicine_id = int(request.form["medicine_id"])
    name = request.form["name"].strip()
    category = request.form["category"].strip()
    price = float(request.form["price"])
    stock = int(request.form["stock"])
    manufacturer = request.form["manufacturer"].strip()

    if not name or not category or not manufacturer:
        raise ValueError("Name, category and manufacturer cannot be empty.")
    if price < 0 or stock < 0:
        raise ValueError("Price and stock cannot be negative.")

    return {
        "medicine_id": medicine_id,
        "name": name,
        "category": category,
        "price": price,
        "stock": stock,
        "manufacturer": manufacturer
    }


@app.route("/")
def home():
    total_medicines = medicines.count_documents({})
    total_stock = sum(doc.get("stock", 0) for doc in medicines.find({}, {"stock": 1}))
    low_stock_count = medicines.count_documents({"stock": {"$lt": 30}})
    return render_template(
        "home.html",
        total_medicines=total_medicines,
        total_stock=total_stock,
        low_stock_count=low_stock_count
    )


@app.route("/add", methods=["GET", "POST"])
def add_medicine():
    if request.method == "POST":
        try:
            medicine = read_medicine_form()
            medicines.insert_one(medicine)
            flash("Medicine added successfully.", "success")
            return redirect(url_for("view_medicines"))
        except DuplicateKeyError:
            flash("That Medicine ID already exists. Use a different ID.", "error")
        except (ValueError, KeyError) as error:
            flash(f"Please check the form: {error}", "error")
    return render_template("add_medicine.html")


@app.route("/medicines")
def view_medicines():
    # Sorting by medicine name makes the list easier to scan.
    all_medicines = list(medicines.find().sort("name", ASCENDING))
    return render_template("medicines.html", medicines=all_medicines)


@app.route("/search", methods=["GET", "POST"])
def search_medicine():
    results = []
    searched = False
    if request.method == "POST":
        searched = True
        term = request.form.get("term", "").strip()
        if term:
            # Search by numeric ID when the input is digits; otherwise by name.
            if term.isdigit():
                results = list(medicines.find({"medicine_id": int(term)}))
            else:
                results = list(medicines.find(
                    {"name": {"$regex": term, "$options": "i"}}
                ))
    return render_template("search.html", medicines=results, searched=searched)


@app.route("/update", methods=["GET", "POST"])
def update_stock():
    updated = None
    if request.method == "POST":
        try:
            medicine_id = int(request.form["medicine_id"])
            new_stock = int(request.form["new_stock"])
            if new_stock < 0:
                raise ValueError("Stock cannot be negative.")

            result = medicines.update_one(
                {"medicine_id": medicine_id},
                {"$set": {"stock": new_stock}}
            )
            if result.matched_count:
                updated = medicines.find_one({"medicine_id": medicine_id})
                flash("Stock updated successfully.", "success")
            else:
                flash("No medicine found with that Medicine ID.", "error")
        except (ValueError, KeyError) as error:
            flash(f"Please enter valid values: {error}", "error")
    return render_template("update_stock.html", medicine=updated)


@app.route("/delete", methods=["GET", "POST"])
def delete_medicine():
    if request.method == "POST":
        try:
            medicine_id = int(request.form["medicine_id"])
            result = medicines.delete_one({"medicine_id": medicine_id})
            if result.deleted_count:
                # Verify deletion by checking that the document is now absent.
                still_exists = medicines.find_one({"medicine_id": medicine_id})
                if still_exists is None:
                    flash("Medicine deleted and deletion verified.", "success")
                else:
                    flash("Delete request completed, but the document still exists.", "error")
            else:
                flash("No medicine found with that Medicine ID.", "error")
        except (ValueError, KeyError):
            flash("Please enter a valid numeric Medicine ID.", "error")
    return render_template("delete_medicine.html")


@app.route("/queries")
def query_practice():
    category = request.args.get("category", "").strip()
    manufacturer = request.args.get("manufacturer", "").strip()
    selected = request.args.get("filter", "all")

    query = {}
    if selected == "category" and category:
        query = {"category": {"$regex": category, "$options": "i"}}
    elif selected == "over50":
        query = {"price": {"$gt": 50}}
    elif selected == "under100":
        query = {"price": {"$lt": 100}}
    elif selected == "lowstock":
        query = {"stock": {"$lt": 30}}
    elif selected == "manufacturer" and manufacturer:
        query = {"manufacturer": {"$regex": manufacturer, "$options": "i"}}

    sort_field = request.args.get("sort", "")
    sort_direction = ASCENDING if request.args.get("direction") == "asc" else DESCENDING
    cursor = medicines.find(query)
    if sort_field in ("price", "stock"):
        cursor = cursor.sort(sort_field, sort_direction)
    rows = list(cursor)
    return render_template(
        "queries.html", medicines=rows, selected=selected,
        category=category, manufacturer=manufacturer,
        sort_field=sort_field, direction=request.args.get("direction", "desc")
    )


@app.route("/suppliers")
def suppliers():
    # Embedded supplier data is stored inside each medicine document.
    rows = list(medicines.find({"supplier": {"$exists": True}}).sort("name", ASCENDING))
    return render_template("suppliers.html", medicines=rows)


@app.route("/report")
def inventory_report():
    total_medicines = medicines.count_documents({})
    totals = list(medicines.aggregate([
        {"$group": {"_id": None, "total_stock": {"$sum": "$stock"}}}
    ]))
    total_stock = totals[0]["total_stock"] if totals else 0
    low_stock = list(medicines.find({"stock": {"$lt": 30}}).sort("stock", ASCENDING))
    most_expensive = medicines.find_one(sort=[("price", DESCENDING)])
    cheapest = medicines.find_one(sort=[("price", ASCENDING)])

    return render_template(
        "report.html",
        total_medicines=total_medicines,
        total_stock=total_stock,
        low_stock=low_stock,
        most_expensive=most_expensive,
        cheapest=cheapest
    )


@app.route("/health")
def health():
    try:
        client.admin.command("ping")
        return "Flask is running and MongoDB connection is successful."
    except ConnectionFailure:
        return "Flask is running, but MongoDB connection failed. Check MongoDB Server.", 503


if __name__ == "__main__":
    # debug=True is convenient for local development; do not use it in production.
    app.run(debug=True)
