import json
import os
import sqlite3
import smtplib
import uuid
from datetime import datetime
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib import request as urllib_request


class SMTPConfig:
    @staticmethod
    def from_env():
        return {
            "host": os.getenv("SMTP_HOST", ""),
            "port": int(os.getenv("SMTP_PORT", "587")),
            "username": os.getenv("SMTP_USERNAME", ""),
            "password": os.getenv("SMTP_PASSWORD", ""),
            "from_address": os.getenv("SMTP_FROM", "orders@dutch3dstore.nl"),
            "use_tls": os.getenv("SMTP_STARTTLS", "true").lower() == "true",
        }


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
MAIL_DIR = ROOT / "mail"
DB_PATH = DATA_DIR / "orders.db"
ADMIN_TOKENS = {}
ADMIN_ROLES = {}
ADMIN_USERS_DB = DATA_DIR / "admin_users.db"

PRODUCTS = [
    {
        "id": 1,
        "name": "3D Sleutelhanger",
        "price": 4.95,
        "category": "Sleutelhangers",
        "image": "https://placehold.co/400x400?text=Sleutelhanger",
        "description": "Stevige 3D-geprinte sleutelhanger.",
        "customizable": True,
        "customLabel": "Naam op de sleutelhanger"
    },
    {
        "id": 2,
        "name": "Naamplaatje",
        "price": 9.95,
        "category": "Naamplaatjes",
        "image": "https://placehold.co/400x400?text=Naamplaatje",
        "description": "Persoonlijk naamplaatje uit de 3D-printer.",
        "customizable": True,
        "customLabel": "Tekst voor het naamplaatje"
    },
    {
        "id": 3,
        "name": "Desk Organizer",
        "price": 19.95,
        "category": "Bureau",
        "image": "https://placehold.co/400x400?text=Desk+Organizer",
        "description": "Houd je bureau netjes met deze organizer.",
        "customizable": False
    },
    {
        "id": 4,
        "name": "Mini Kamerplant",
        "price": 12.95,
        "category": "Decoratie",
        "image": "https://placehold.co/400x400?text=Kamerplant",
        "description": "Leuk decoratie-item voor jouw bureau of kamer.",
        "customizable": False
    }
]


def init_db():
    DATA_DIR.mkdir(exist_ok=True)
    MAIL_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            customer_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            message TEXT,
            payment_method TEXT,
            payment_status TEXT,
            items TEXT NOT NULL,
            total REAL NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'new'
        )
    """)
    conn.commit()
    conn.close()

    admin_conn = sqlite3.connect(ADMIN_USERS_DB)
    admin_conn.execute("""
        CREATE TABLE IF NOT EXISTS admin_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    admin_conn.commit()
    admin_conn.close()

    seed_default_admin()


def seed_default_admin():
    admin_conn = sqlite3.connect(ADMIN_USERS_DB)
    count = admin_conn.execute("SELECT COUNT(*) FROM admin_users").fetchone()[0]
    if count == 0:
        admin_conn.execute(
            "INSERT INTO admin_users (email, password, role) VALUES (?, ?, ?)",
            ("owner@dutch3dstore.nl", "owner123", "owner"),
        )
        admin_conn.execute(
            "INSERT INTO admin_users (email, password, role) VALUES (?, ?, ?)",
            ("admin@dutch3dstore.nl", "admin123", "admin"),
        )
    admin_conn.commit()
    admin_conn.close()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_admin_emails():
    raw = os.getenv("ADMIN_EMAILS", "owner@dutch3dstore.nl,admin@dutch3dstore.nl,info@dutch3dstore.nl")
    return [email.strip().lower() for email in raw.split(",") if email.strip()]


def get_admin_user(email, password=None):
    admin_conn = sqlite3.connect(ADMIN_USERS_DB)
    admin_conn.row_factory = sqlite3.Row
    if password is None:
        row = admin_conn.execute("SELECT * FROM admin_users WHERE email = ?", (email.lower(),)).fetchone()
    else:
        row = admin_conn.execute(
            "SELECT * FROM admin_users WHERE email = ? AND password = ?",
            (email.lower(), password),
        ).fetchone()
    admin_conn.close()
    return dict(row) if row else None


def create_admin_user(email, password, role="admin"):
    admin_conn = sqlite3.connect(ADMIN_USERS_DB)
    try:
        admin_conn.execute(
            "INSERT INTO admin_users (email, password, role) VALUES (?, ?, ?)",
            (email.lower(), password, role),
        )
        admin_conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        admin_conn.close()


def get_admin_identity(params, headers):
    admin_key = params.get("adminKey", [None])[0]
    token = params.get("adminToken", [None])[0]
    if not token:
        auth_header = headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1]
    if not token:
        token = headers.get("X-Admin-Token", "")
    if admin_key == os.getenv("ADMIN_KEY", "admin123"):
        return {"email": None, "role": "admin"}
    if token and token in ADMIN_TOKENS:
        email = ADMIN_TOKENS[token]
        role = ADMIN_ROLES.get(token, "admin")
        return {"email": email, "role": role}
    return None


def is_admin_request(params, headers):
    return get_admin_identity(params, headers) is not None


def is_owner_request(params, headers):
    identity = get_admin_identity(params, headers)
    return identity is not None and identity.get("role") == "owner"


def validate_admin_login(email, password):
    normalized_email = (email or "").strip().lower()
    allowed_emails = get_admin_emails()
    if normalized_email not in allowed_emails:
        return False
    if get_admin_user(normalized_email, password):
        return True
    expected_password = os.getenv("ADMIN_PASSWORD", "admin123")
    return password == expected_password


def send_order_email(order):
    msg = EmailMessage()
    msg["Subject"] = f"Bevestiging van je bestelling {order['id']}"
    msg["From"] = os.getenv("SMTP_FROM", "orders@dutch3dstore.nl")
    msg["To"] = order["email"]
    body = (
        f"Beste {order['customer_name']},\n\n"
        f"Bedankt voor je bestelling bij Dutch3DStore.\n"
        f"Bestelnummer: {order['id']}\n"
        f"Totaal: €{order['total']:.2f}\n\n"
        f"Je bestelling wordt zo snel mogelijk verwerkt."
    )
    msg.set_content(body)

    smtp_cfg = SMTPConfig.from_env()
    if smtp_cfg["host"]:
        try:
            with smtplib.SMTP(smtp_cfg["host"], smtp_cfg["port"]) as smtp:
                if smtp_cfg["use_tls"]:
                    smtp.starttls()
                if smtp_cfg["username"] and smtp_cfg["password"]:
                    smtp.login(smtp_cfg["username"], smtp_cfg["password"])
                smtp.send_message(msg)
            return True, None
        except Exception as exc:
            return False, str(exc)

    mail_path = MAIL_DIR / f"{order['id']}.eml"
    mail_path.write_text(msg.as_string(), encoding="utf-8")
    return False, "SMTP not configured; email saved locally for review"


def create_payment_url(order):
    payment_method = order.get("payment_method", "bank")
    order_id = order["id"]
    if payment_method == "stripe":
        stripe_secret = os.getenv("STRIPE_SECRET_KEY", "")
        if stripe_secret:
            payload = json.dumps({
                "mode": "payment",
                "success_url": f"{os.getenv('SITE_URL', 'http://127.0.0.1:8000')}/order-status.html?orderId={order_id}",
                "cancel_url": f"{os.getenv('SITE_URL', 'http://127.0.0.1:8000')}/checkout.html",
                "line_items": [{
                    "price_data": {
                        "currency": "eur",
                        "product_data": {"name": f"Dutch3DStore order {order_id}"},
                        "unit_amount": int(order["total"] * 100),
                    },
                    "quantity": 1,
                }],
                "metadata": {"order_id": order_id},
            }).encode("utf-8")
            req = urllib_request.Request(
                "https://api.stripe.com/v1/checkout/sessions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {stripe_secret}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urllib_request.urlopen(req, timeout=10) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    return data.get("url", "")
            except Exception:
                pass
        return f"https://checkout.stripe.com/pay/cs_test_{order_id}"

    if payment_method == "paypal":
        client_id = os.getenv("PAYPAL_CLIENT_ID", "")
        client_secret = os.getenv("PAYPAL_CLIENT_SECRET", "")
        if client_id and client_secret:
            token_req = urllib_request.Request(
                "https://api-m.paypal.com/v1/oauth2/token",
                data=b"grant_type=client_credentials",
                headers={"Authorization": "Basic " + (client_id + ":" + client_secret).encode("utf-8").decode("utf-8")},
                method="POST",
            )
            try:
                with urllib_request.urlopen(token_req, timeout=10) as response:
                    token_data = json.loads(response.read().decode("utf-8"))
                    access_token = token_data.get("access_token")
                    if access_token:
                        order_payload = json.dumps({
                            "intent": "CAPTURE",
                            "purchase_units": [{
                                "reference_id": order_id,
                                "amount": {"currency_code": "EUR", "value": f"{order['total']:.2f}"},
                            }],
                            "application_context": {
                                "return_url": f"{os.getenv('SITE_URL', 'http://127.0.0.1:8000')}/order-status.html?orderId={order_id}",
                                "cancel_url": f"{os.getenv('SITE_URL', 'http://127.0.0.1:8000')}/checkout.html",
                            },
                        }).encode("utf-8")
                        pay_req = urllib_request.Request(
                            "https://api-m.paypal.com/v2/checkout/orders",
                            data=order_payload,
                            headers={
                                "Authorization": f"Bearer {access_token}",
                                "Content-Type": "application/json",
                            },
                            method="POST",
                        )
                        with urllib_request.urlopen(pay_req, timeout=10) as response:
                            pay_data = json.loads(response.read().decode("utf-8"))
                            for link in pay_data.get("links", []):
                                if link.get("rel") == "approve":
                                    return link.get("href", "")
            except Exception:
                pass
        return f"https://www.paypal.com/checkoutnow?token={order_id}"

    return ""


def serialize_order(row):
    return {
        "id": row["id"],
        "customerName": row["customer_name"],
        "email": row["email"],
        "phone": row["phone"],
        "address": row["address"],
        "message": row["message"],
        "paymentMethod": row["payment_method"],
        "paymentStatus": row["payment_status"],
        "items": json.loads(row["items"]),
        "total": float(row["total"]),
        "createdAt": row["created_at"],
        "status": row["status"],
    }


def update_order_status(order_id, status, payment_status=None):
    conn = get_db()
    if payment_status is None:
        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    else:
        conn.execute("UPDATE orders SET status = ?, payment_status = ? WHERE id = ?", (status, payment_status, order_id))
    conn.commit()
    conn.close()


def extract_order_id(payload):
    if not payload:
        return None
    if isinstance(payload, dict):
        metadata = payload.get("data", {}).get("object", {}).get("metadata", {})
        if metadata.get("order_id"):
            return metadata.get("order_id")
        if payload.get("metadata", {}).get("order_id"):
            return payload.get("metadata", {}).get("order_id")
        resource = payload.get("resource", {})
        if isinstance(resource, dict):
            purchase_units = resource.get("purchase_units", [])
            if purchase_units:
                return purchase_units[0].get("reference_id")
        return payload.get("order_id")
    return None


class Dutch3DHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Admin-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Admin-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/products":
            self._send_json(PRODUCTS)
            return

        if parsed.path == "/api/orders":
            params = parse_qs(parsed.query)
            if not is_admin_request(params, self.headers):
                self._send_json({"error": "Admin access denied"}, 403)
                return
            conn = get_db()
            rows = conn.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
            conn.close()
            self._send_json([serialize_order(row) for row in rows])
            return

        if parsed.path in {"/api/orders/status", "/api/order-status"}:
            params = parse_qs(parsed.query)
            order_id = params.get("orderId", [None])[0]
            email = params.get("email", [None])[0]
            if not order_id or not email:
                self._send_json({"error": "Missing orderId or email"}, 400)
                return
            conn = get_db()
            row = conn.execute("SELECT * FROM orders WHERE id = ? AND email = ?", (order_id, email)).fetchone()
            conn.close()
            if not row:
                self._send_json({"error": "Order not found"}, 404)
                return
            self._send_json(serialize_order(row))
            return

        if parsed.path == "/health":
            self._send_json({"status": "ok"})
            return

        path = parsed.path
        if path == "/":
            path = "/index.html"
        file_path = (ROOT / path.lstrip("/")).resolve()
        if not str(file_path).startswith(str(ROOT)):
            self.send_error(403)
            return

        if file_path.is_dir():
            file_path = file_path / "index.html"
        if file_path.exists():
            self.send_response(200)
            content_type = "text/html; charset=utf-8"
            if file_path.suffix == ".css":
                content_type = "text/css; charset=utf-8"
            elif file_path.suffix == ".js":
                content_type = "application/javascript; charset=utf-8"
            elif file_path.suffix == ".json":
                content_type = "application/json; charset=utf-8"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(file_path.stat().st_size))
            self.end_headers()
            with file_path.open("rb") as fh:
                self.wfile.write(fh.read())
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/orders":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")

            order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
            created_at = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
            items = payload.get("items", [])
            total = float(payload.get("total", 0))
            payment_method = payload.get("paymentMethod", "bank")
            payment_status = "pending"
            if payment_method in {"stripe", "paypal"}:
                payment_status = "redirected"

            order = {
                "id": order_id,
                "customer_name": payload.get("name", "Guest"),
                "email": payload.get("email", ""),
                "phone": payload.get("phone", ""),
                "address": payload.get("address", ""),
                "message": payload.get("message", ""),
                "payment_method": payment_method,
                "payment_status": payment_status,
                "items": items,
                "total": total,
                "created_at": created_at,
                "status": "new",
            }

            conn = get_db()
            conn.execute(
                "INSERT INTO orders (id, customer_name, email, phone, address, message, payment_method, payment_status, items, total, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    order["id"],
                    order["customer_name"],
                    order["email"],
                    order["phone"],
                    order["address"],
                    order["message"],
                    order["payment_method"],
                    order["payment_status"],
                    json.dumps(order["items"]),
                    order["total"],
                    order["created_at"],
                    order["status"],
                ),
            )
            conn.commit()
            conn.close()

            email_sent, email_message = send_order_email(order)
            payment_url = create_payment_url(order)

            self._send_json({
                "success": True,
                "order": {
                    **order,
                    "emailSent": email_sent,
                    "emailMessage": email_message,
                    "paymentUrl": payment_url,
                },
            })
            return

        if parsed.path == "/api/admin/login":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            email = payload.get("email", "")
            password = payload.get("password", "")
            if validate_admin_login(email, password):
                token = uuid.uuid4().hex
                role = get_admin_user(email, password)
                role_name = role.get("role", "admin") if role else "admin"
                ADMIN_TOKENS[token] = email
                ADMIN_ROLES[token] = role_name
                self._send_json({"success": True, "token": token, "email": email, "role": role_name})
                return
            self._send_json({"error": "Invalid credentials"}, 401)
            return

        if parsed.path == "/api/admin/users":
            params = parse_qs(parsed.query)
            if not is_admin_request(params, self.headers):
                self._send_json({"error": "Admin access denied"}, 403)
                return
            conn = sqlite3.connect(ADMIN_USERS_DB)
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT email, role, created_at FROM admin_users ORDER BY id").fetchall()
            conn.close()
            self._send_json([{"email": row["email"], "role": row["role"], "createdAt": row["created_at"]} for row in rows])
            return

        if parsed.path == "/api/admin/users/create":
            params = parse_qs(parsed.query)
            if not is_owner_request(params, self.headers):
                self._send_json({"error": "Owner access required"}, 403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            email = (payload.get("email") or "").strip().lower()
            password = payload.get("password") or ""
            role = (payload.get("role") or "admin").strip().lower()
            if not email or not password:
                self._send_json({"error": "Missing email or password"}, 400)
                return
            if role not in {"admin", "owner"}:
                role = "admin"
            created = create_admin_user(email, password, role)
            if not created:
                self._send_json({"error": "User already exists"}, 409)
                return
            self._send_json({"success": True, "email": email, "role": role})
            return

        if parsed.path == "/api/admin/orders/update":
            params = parse_qs(parsed.query)
            if not is_admin_request(params, self.headers):
                self._send_json({"error": "Admin access denied"}, 403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            order_id = payload.get("id")
            status = payload.get("status")
            if not order_id or not status:
                self._send_json({"error": "Missing data"}, 400)
                return
            update_order_status(order_id, status)
            self._send_json({"success": True})
            return

        if parsed.path == "/api/admin/orders/delete":
            params = parse_qs(parsed.query)
            if not is_admin_request(params, self.headers):
                self._send_json({"error": "Admin access denied"}, 403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            order_id = payload.get("id")
            if not order_id:
                self._send_json({"error": "Missing id"}, 400)
                return
            conn = get_db()
            conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            conn.commit()
            conn.close()
            self._send_json({"success": True})
            return

        if parsed.path == "/api/webhooks/stripe":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            event_type = payload.get("type", "")
            if event_type in {"checkout.session.completed", "payment_intent.succeeded"}:
                order_id = extract_order_id(payload)
                if order_id:
                    update_order_status(order_id, "paid", "completed")
            self._send_json({"received": True})
            return

        if parsed.path == "/api/webhooks/paypal":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body or "{}")
            event_type = payload.get("event_type", "")
            if event_type.endswith("COMPLETED") or event_type.endswith("SUCCEEDED"):
                order_id = extract_order_id(payload)
                if order_id:
                    update_order_status(order_id, "paid", "completed")
            self._send_json({"received": True})
            return

        self._send_json({"error": "Not found"}, 404)


if __name__ == "__main__":
    init_db()
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Dutch3DHandler)
    print(f"Dutch3DStore backend running on http://{host}:{port}")
    server.serve_forever()
