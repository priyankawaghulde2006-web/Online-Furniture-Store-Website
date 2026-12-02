from flask import Flask, render_template, redirect, url_for, session, request, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

from models import db, Product, User, Order, OrderItem

# ----------------- APP INIT -----------------
app = Flask(__name__)
app.secret_key = "secret123"

# ----------------- DATABASE CONFIG -----------------
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///db.sqlite3"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

# ----------------- CONTEXT PROCESSOR -----------------
# Makes current_user & is_admin available in ALL templates
@app.context_processor
def inject_user():
    user = None
    is_admin = False

    if session.get("user_id"):
        user = User.query.get(session["user_id"])
        if user:
            is_admin = user.is_admin

    return dict(current_user=user, is_admin=is_admin)

# ----------------- ADMIN DECORATOR -----------------
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Login required")
            return redirect(url_for("login"))

        user = User.query.get(session["user_id"])
        if not user or not user.is_admin:
            flash("Unauthorized access")
            return redirect(url_for("home"))

        return f(*args, **kwargs)
    return wrapper

# ----------------- INITIALIZE DATABASE -----------------
with app.app_context():
    db.create_all()

    if Product.query.count() == 0:
        default_products = [
            Product(name="Aura Plastic Chair", price=1710, old_price=2300, image="chair1.jpg", description="Comfortable plastic chair"),
            Product(name="Grace Plastic Chair", price=1710, old_price=2300, image="chair2.jpg", description="Elegant design"),
            Product(name="Aura Chair Gold", price=1710, old_price=2300, image="chair3.jpg", description="Premium finish"),
            Product(name="Shoe Cabinet Oak", price=5849, old_price=16900, image="cabinet.jpg", description="Wooden cabinet"),
            Product(name="Dining Table Walnut", price=12000, old_price=15000, image="table1.jpg", description="Elegant dining table"),
            Product(name="Office Chair Black", price=3200, old_price=4000, image="chair4.jpg", description="Ergonomic office chair"),
            Product(name="Bookshelf Teak", price=8900, old_price=12000, image="shelf1.jpg", description="Spacious bookshelf"),
            Product(name="Sofa Set Grey", price=25000, old_price=30000, image="sofa1.jpg", description="Comfortable 3+2 sofa set"),
        ]
        db.session.add_all(default_products)
        db.session.commit()

# ----------------- HOME -----------------
@app.route("/")
def home(): 
    products = Product.query.limit(4).all()
    return render_template("home.html", products=products)

# ----------------- PRODUCTS -----------------
@app.route("/products")
def products():
    page = request.args.get("page", 1, type=int)
    products_paginated = Product.query.paginate(page=page, per_page=8)
    return render_template("products.html", products=products_paginated)

# ----------------- PRODUCT DETAIL -----------------
@app.route("/product/<int:id>")
def product_detail(id):
    product = Product.query.get_or_404(id)
    return render_template("product_detail.html", product=product)

# ----------------- CART -----------------
@app.route("/cart")
def cart():
    cart_data = session.get("cart", {})
    items = []
    total = 0

    for pid, qty in cart_data.items():
        product = Product.query.get(int(pid))
        if product:
            total += product.price * qty
            items.append((product, qty))

    return render_template("cart.html", items=items, total=total)

@app.route("/cart/add/<int:id>")
def add_cart(id):
    cart_data = session.get("cart", {})
    cart_data[str(id)] = cart_data.get(str(id), 0) + 1
    session["cart"] = cart_data
    flash("Product added to cart!")
    return redirect(request.referrer or url_for("products"))

@app.route("/cart/remove/<int:id>")
def remove_cart(id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(id), None)
    session["cart"] = cart_data
    flash("Product removed from cart!")
    return redirect(url_for("cart"))

# ----------------- CHECKOUT -----------------
@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if not session.get("user_id"):
        flash("Please login to place an order")
        return redirect(url_for("login"))

    cart_data = session.get("cart", {})
    items = []
    total = 0

    for pid, qty in cart_data.items():
        product = Product.query.get(int(pid))
        if product:
            total += product.price * qty
            items.append((product, qty))

    if request.method == "POST":
        # Create Order
        order = Order(
            user_id=session["user_id"],
            total_amount=total
        )
        db.session.add(order)
        db.session.commit()

        # Save Order Items
        for product, qty in items:
            order_item = OrderItem(
                order_id=order.id,
                product_name=product.name,
                price=product.price,
                quantity=qty
            )
            db.session.add(order_item)

        db.session.commit()

        session["cart"] = {}
        flash("Order placed successfully!")
        return redirect(url_for("order_history"))

    return render_template("checkout.html", items=items, total=total)


# ----------------- WISHLIST -----------------
@app.route("/wishlist")
def wishlist():
    wishlist_ids = session.get("wishlist", [])
    items = Product.query.filter(Product.id.in_(wishlist_ids)).all()
    return render_template("wishlist.html", items=items)

@app.route("/wishlist/add/<int:id>")
def add_wishlist(id):
    wishlist_ids = session.get("wishlist", [])
    if id not in wishlist_ids:
        wishlist_ids.append(id)
    session["wishlist"] = wishlist_ids
    flash("Added to wishlist!")
    return redirect(request.referrer or url_for("products"))

@app.route("/wishlist/remove/<int:id>")
def remove_wishlist(id):
    wishlist_ids = session.get("wishlist", [])
    if id in wishlist_ids:
        wishlist_ids.remove(id)
    session["wishlist"] = wishlist_ids
    flash("Removed from wishlist!")
    return redirect(url_for("wishlist"))

# ----------------- AUTH -----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        if User.query.filter_by(username=username).first():
            flash("Username already exists")
        elif User.query.filter_by(email=email).first():
            flash("Email already registered")
        else:
            user = User(username=username, email=email, password=password)
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.id
            flash("Registration successful!")
            return redirect(url_for("home"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user_id"] = user.id
            flash("Login successful!")
            return redirect(url_for("home"))
        else:
            flash("Invalid username or password")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("Logged out successfully")
    return redirect(url_for("home"))

@app.route("/profile")
def profile():
    if not session.get("user_id"):
        flash("Login required")
        return redirect(url_for("login"))

    user = User.query.get(session["user_id"])
    return render_template("profile.html", user=user)

# ----------------- ADMIN PANEL -----------------
# ----------------- ADMIN PANEL -----------------
@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin():
    if request.method == "POST":
        # Add new product
        product = Product(
            name=request.form["name"],
            price=int(request.form["price"]),
            old_price=int(request.form.get("old_price") or 0),
            image=request.form["image"],
            description=request.form["description"]
        )
        db.session.add(product)
        db.session.commit()
        flash("Product added successfully!")
        return redirect(url_for("admin"))

    products = Product.query.all()
    users = User.query.all()
    return render_template("admin.html", products=products, users=users)


@app.route("/admin/product/remove/<int:id>")
@admin_required
def remove_product(id):
    product = Product.query.get_or_404(id)
    db.session.delete(product)
    db.session.commit()
    flash("Product removed successfully!")
    return redirect(url_for("admin"))

# ----------------- EDIT PRODUCT -----------------
@app.route('/admin/product/edit/<int:product_id>', methods=['GET', 'POST'])
@admin_required
def edit_product(product_id):
    product = Product.query.get_or_404(product_id)
    
    if request.method == 'POST':
        product.name = request.form['name']
        product.price = int(request.form['price'])
        product.old_price = int(request.form.get('old_price') or 0)
        product.image = request.form['image']
        product.description = request.form['description']
        
        db.session.commit()
        flash(f'Product {product.name} updated successfully!', 'success')
        return redirect(url_for('admin'))
    
    return render_template('edit_product.html', product=product)



# ----------------- DELETE USER -----------------
# ----------------- DELETE USER -----------------
@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        flash("Cannot delete admin user!", "danger")
        return redirect(url_for('admin'))
    try:
        db.session.delete(user)
        db.session.commit()
        flash(f'User {user.username} deleted successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting user: {str(e)}', 'danger')
    return redirect(url_for('admin'))


# ----------------- ADMIN VIEW USER ORDERS -----------------
@app.route('/admin/users/<int:user_id>/orders')
@admin_required
def admin_user_orders(user_id):
    user = User.query.get_or_404(user_id)
    orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    return render_template("admin_user_orders.html", user=user, orders=orders)



@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        message = request.form["message"]

        # Later you can save this to DB or send email
        flash("Thank you for contacting us! We'll get back to you soon.")

        return redirect(url_for("contact"))

    return render_template("contact.html")

@app.route("/faq")
def faq():
    return render_template("faq.html")

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

@app.route("/terms")
def terms():
    return render_template("terms.html")

@app.route("/shipping")
def shipping():
    return render_template("shipping.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/orders")
def order_history():
    if not session.get("user_id"):
        flash("Login required")
        return redirect(url_for("login"))

    orders = Order.query.filter_by(
        user_id=session["user_id"]
    ).order_by(Order.created_at.desc()).all()

    return render_template("orders.html", orders=orders)





# ----------------- RUN -----------------
if __name__ == "__main__":
    app.run(debug=True)
