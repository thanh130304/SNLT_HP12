from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "secret_key_1234"
DATABASE = 'database.db'

UPLOAD_FOLDER = 'static/images'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

# --- Database setup ---
def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    # Users
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE,
                    phone TEXT UNIQUE,
                    email TEXT UNIQUE,
                    password TEXT,
                    role TEXT
                 )''')
    # Products
    c.execute('''CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    category TEXT,
                    price REAL,
                    quantity INTEGER,
                    image TEXT
                 )''')
    # Cart
    c.execute('''CREATE TABLE IF NOT EXISTS cart (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    product_id INTEGER,
                    quantity INTEGER,
                    FOREIGN KEY(user_id) REFERENCES users(id),
                    FOREIGN KEY(product_id) REFERENCES products(id)
                 )''')
    conn.commit()
    conn.close()

init_db()

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# --- Routes ---
@app.route('/')
def index():
    return redirect(url_for('login'))

# --- Register ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        phone = request.form['phone']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, phone, email, password, role) VALUES (?, ?, ?, ?, ?)',
                         (username, phone, email, hashed_password, role))
            conn.commit()
            flash('Đăng ký thành công, vui lòng đăng nhập!', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username, email hoặc số điện thoại đã tồn tại', 'danger')
        finally:
            conn.close()
    return render_template('register.html')

# --- Login ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_input = request.form['login_input']
        password = request.form['password']

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username=? OR phone=? OR email=?',
                            (login_input, login_input, login_input)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('buy'))
        else:
            flash('Đăng nhập thất bại', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- Admin ---
@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = get_db_connection()
    product_to_edit = None

    # Thêm/Sửa sản phẩm
    if request.method == 'POST':
        name = request.form['name']
        category = request.form['category']
        price = request.form['price']
        quantity = request.form['quantity']

        file = request.files.get('image')
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = 'images/' + filename
        else:
            image_path = request.form.get('current_image', '')

        edit_id = request.form.get('edit_id')
        if edit_id:
            conn.execute('UPDATE products SET name=?, category=?, price=?, quantity=?, image=? WHERE id=?',
                         (name, category, price, quantity, image_path, edit_id))
        else:
            conn.execute('INSERT INTO products (name, category, price, quantity, image) VALUES (?, ?, ?, ?, ?)',
                         (name, category, price, quantity, image_path))
        conn.commit()
        return redirect(url_for('admin'))

    # Xóa sản phẩm
    delete_id = request.args.get('delete')
    if delete_id:
        conn.execute('DELETE FROM products WHERE id=?', (delete_id,))
        conn.commit()
        return redirect(url_for('admin'))

    # Chỉnh sửa sản phẩm
    edit_id = request.args.get('edit')
    if edit_id:
        product_to_edit = conn.execute('SELECT * FROM products WHERE id=?', (edit_id,)).fetchone()

    products = conn.execute('SELECT * FROM products').fetchall()
    conn.close()
    return render_template('admin.html', products=products, product_to_edit=product_to_edit)

# --- Buy page ---
@app.route('/buy')
def buy():
    if 'role' not in session or session['role'] != 'customer':
        return redirect(url_for('login'))
    conn = get_db_connection()
    products = conn.execute('SELECT * FROM products').fetchall()
    conn.close()
    return render_template('buy.html', products=products)

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'role' not in session or session['role'] != 'customer':
        return jsonify({'error':'Not logged in'}), 403

    data = request.get_json()
    try:
        qty_to_add = int(data.get('quantity', 1))
    except:
        qty_to_add = 1

    conn = get_db_connection()
    product = conn.execute('SELECT quantity FROM products WHERE id=?', (product_id,)).fetchone()
    if not product:
        conn.close()
        return jsonify({'error':'Product not found'}), 404

    if qty_to_add > product['quantity']:
        conn.close()
        return jsonify({'error':'Not enough stock'}), 400

    # Kiểm tra cart
    cart_item = conn.execute('SELECT quantity FROM cart WHERE user_id=? AND product_id=?',
                             (session['user_id'], product_id)).fetchone()
    if cart_item:
        new_qty = cart_item['quantity'] + qty_to_add
        if new_qty > product['quantity']:
            conn.close()
            return jsonify({'error':'Not enough stock'}), 400
        conn.execute('UPDATE cart SET quantity=? WHERE user_id=? AND product_id=?',
                     (new_qty, session['user_id'], product_id))
    else:
        conn.execute('INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, ?)',
                     (session['user_id'], product_id, qty_to_add))

    conn.commit()
    conn.close()
    return jsonify({'success':True})

# --- Cart page ---
@app.route('/cart', methods=['GET', 'POST'])
def cart():
    if 'role' not in session or session['role'] != 'customer':
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()

    if request.method == 'POST':
        # Lấy sản phẩm trong cart
        items = conn.execute('''
            SELECT cart.product_id, cart.quantity, products.quantity as stock
            FROM cart JOIN products ON cart.product_id = products.id
            WHERE cart.user_id=?
        ''', (user_id,)).fetchall()

        # Trừ số lượng trong products
        for item in items:
            new_stock = max(0, item['stock'] - item['quantity'])
            conn.execute('UPDATE products SET quantity=? WHERE id=?', (new_stock, item['product_id']))

        # Xóa cart
        conn.execute('DELETE FROM cart WHERE user_id=?', (user_id,))
        conn.commit()
        flash('Thanh toán thành công!', 'success')

    # Load cart
    items = conn.execute('''
        SELECT cart.id as cart_id, products.name, products.category, products.price, products.image, cart.quantity
        FROM cart JOIN products ON cart.product_id = products.id
        WHERE cart.user_id=?
    ''', (user_id,)).fetchall()
    conn.close()
    return render_template('cart.html', items=items)

# --- Remove from cart ---
@app.route('/remove_cart/<int:cart_id>')
def remove_cart(cart_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM cart WHERE id=?', (cart_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('cart'))

if __name__ == "__main__":
    app.run(debug=True)
