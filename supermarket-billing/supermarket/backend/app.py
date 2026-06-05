from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3

app = Flask(__name__)
CORS(app)
DB_PATH = "supermarket.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        stock INTEGER NOT NULL,
        barcode TEXT UNIQUE,
        unit TEXT DEFAULT 'pcs'
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_no TEXT UNIQUE NOT NULL,
        customer_name TEXT,
        customer_phone TEXT,
        total REAL NOT NULL,
        discount REAL DEFAULT 0,
        tax REAL DEFAULT 0,
        grand_total REAL NOT NULL,
        payment_mode TEXT DEFAULT 'Cash',
        bill_date TEXT DEFAULT (date('now')),
        bill_time TEXT DEFAULT (time('now'))
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS bill_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        subtotal REAL NOT NULL,
        FOREIGN KEY (bill_id) REFERENCES bills(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )''')
    # Sample products
    c.execute("SELECT COUNT(*) as c FROM products")
    if c.fetchone()['c'] == 0:
        samples = [
            ('Rice (1kg)', 'Groceries', 60.0, 100, 'P001', 'kg'),
            ('Wheat Flour (1kg)', 'Groceries', 45.0, 80, 'P002', 'kg'),
            ('Sugar (1kg)', 'Groceries', 42.0, 90, 'P003', 'kg'),
            ('Salt (1kg)', 'Groceries', 20.0, 150, 'P004', 'kg'),
            ('Cooking Oil (1L)', 'Groceries', 130.0, 60, 'P005', 'L'),
            ('Milk (1L)', 'Dairy', 58.0, 50, 'P006', 'L'),
            ('Butter (100g)', 'Dairy', 55.0, 40, 'P007', 'pcs'),
            ('Cheese (200g)', 'Dairy', 120.0, 30, 'P008', 'pcs'),
            ('Biscuits', 'Snacks', 30.0, 200, 'P009', 'pcs'),
            ('Chips', 'Snacks', 20.0, 150, 'P010', 'pcs'),
            ('Soap', 'Personal Care', 35.0, 100, 'P011', 'pcs'),
            ('Shampoo (200ml)', 'Personal Care', 90.0, 60, 'P012', 'pcs'),
            ('Toothpaste', 'Personal Care', 65.0, 80, 'P013', 'pcs'),
            ('Detergent (1kg)', 'Household', 110.0, 70, 'P014', 'kg'),
            ('Tea (250g)', 'Beverages', 95.0, 90, 'P015', 'pcs'),
        ]
        conn.executemany('INSERT INTO products (name,category,price,stock,barcode,unit) VALUES (?,?,?,?,?,?)', samples)
    conn.commit()
    conn.close()
    print("Supermarket DB ready!")

# PRODUCTS
@app.route('/products', methods=['GET'])
def get_products():
    conn = get_db()
    rows = conn.execute('SELECT * FROM products ORDER BY category, name').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/products', methods=['POST'])
def add_product():
    d = request.json
    try:
        conn = get_db()
        conn.execute('INSERT INTO products (name,category,price,stock,barcode,unit) VALUES (?,?,?,?,?,?)',
            (d['name'], d['category'], d['price'], d['stock'], d.get('barcode',''), d.get('unit','pcs')))
        conn.commit(); conn.close()
        return jsonify({"message": "Product added!"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Barcode already exists!"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/products/<int:pid>', methods=['PUT'])
def update_stock(pid):
    d = request.json
    conn = get_db()
    conn.execute('UPDATE products SET stock=? WHERE id=?', (d['stock'], pid))
    conn.commit(); conn.close()
    return jsonify({"message": "Stock updated!"})

@app.route('/products/<int:pid>', methods=['DELETE'])
def delete_product(pid):
    conn = get_db()
    conn.execute('DELETE FROM products WHERE id=?', (pid,))
    conn.commit(); conn.close()
    return jsonify({"message": "Product deleted!"})

# BILLS
@app.route('/bills', methods=['GET'])
def get_bills():
    conn = get_db()
    bills = conn.execute('SELECT * FROM bills ORDER BY id DESC').fetchall()
    conn.close()
    return jsonify([dict(b) for b in bills])

@app.route('/bills/<int:bid>', methods=['GET'])
def get_bill(bid):
    conn = get_db()
    bill = conn.execute('SELECT * FROM bills WHERE id=?', (bid,)).fetchone()
    items = conn.execute('SELECT * FROM bill_items WHERE bill_id=?', (bid,)).fetchall()
    conn.close()
    if not bill: return jsonify({"error": "Not found"}), 404
    return jsonify({"bill": dict(bill), "items": [dict(i) for i in items]})

@app.route('/bills', methods=['POST'])
def create_bill():
    d = request.json
    try:
        conn = get_db()
        conn.execute('INSERT INTO bills (bill_no,customer_name,customer_phone,total,discount,tax,grand_total,payment_mode) VALUES (?,?,?,?,?,?,?,?)',
            (d['bill_no'], d.get('customer_name','Walk-in Customer'), d.get('customer_phone',''),
             d['total'], d.get('discount',0), d.get('tax',0), d['grand_total'], d.get('payment_mode','Cash')))
        bid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        for item in d['items']:
            conn.execute('INSERT INTO bill_items (bill_id,product_id,product_name,price,quantity,subtotal) VALUES (?,?,?,?,?,?)',
                (bid, item['product_id'], item['product_name'], item['price'], item['quantity'], item['subtotal']))
            conn.execute('UPDATE products SET stock=stock-? WHERE id=?', (item['quantity'], item['product_id']))
        conn.commit(); conn.close()
        return jsonify({"message": "Bill created!", "bill_id": bid}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/bills/<int:bid>', methods=['DELETE'])
def delete_bill(bid):
    conn = get_db()
    conn.execute('DELETE FROM bill_items WHERE bill_id=?', (bid,))
    conn.execute('DELETE FROM bills WHERE id=?', (bid,))
    conn.commit(); conn.close()
    return jsonify({"message": "Bill deleted!"})

# STATS
@app.route('/stats', methods=['GET'])
def get_stats():
    conn = get_db()
    total_bills = conn.execute('SELECT COUNT(*) as c FROM bills').fetchone()['c']
    today_sales = conn.execute("SELECT COALESCE(SUM(grand_total),0) as s FROM bills WHERE bill_date=date('now')").fetchone()['s']
    total_sales = conn.execute("SELECT COALESCE(SUM(grand_total),0) as s FROM bills").fetchone()['s']
    total_products = conn.execute('SELECT COUNT(*) as c FROM products').fetchone()['c']
    low_stock = conn.execute('SELECT COUNT(*) as c FROM products WHERE stock<10').fetchone()['c']
    conn.close()
    return jsonify({"total_bills": total_bills, "today_sales": today_sales,
                    "total_sales": total_sales, "total_products": total_products, "low_stock": low_stock})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
