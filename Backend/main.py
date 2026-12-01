from datetime import datetime
from decimal import Decimal
from math import ceil

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy

# --- App y conexión (XAMPP: usuario root, sin contraseña) ---
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:@localhost:3306/bomberos_project"
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

CORS(app, origins=["http://localhost:5173"])
db = SQLAlchemy(app)

# --- Modelos (reflejan las tablas de la base de datos) ---
class Products(db.Model):
    __tablename__ = "Products"
    id = db.Column(db.Integer, primary_key=True)
    types = db.Column(db.String(20), unique=True, nullable=False)
    prices= db.Column(db.Numeric(10, 2), nullable=False)

class Registers(db.Model):
    __tablename__ = "Registers"
    id = db.Column(db.Integer, primary_key=True)
    plate = db.Column(db.String(10), nullable=False, index=True)
    type_id = db.Column(db.Integer, db.ForeignKey("Products.id"), nullable=False)
    check_in = db.Column(db.DateTime, nullable=False, default=datetime.now)
    check_out = db.Column(db.DateTime, nullable=True)
    price_= db.Column(db.Numeric(10, 2), nullable=True)
    users_id = db.Column(db.Integer, nullable=True)

# --- Utilidad para devolver errores en JSON ---
def error(mensaje, codigo):
    return jsonify({"detail": mensaje}), codigo

# --- Endpoints ---
@app.get("/products")
def listar_products():
    productos = db.session.query(Products).all()
    return jsonify([
        {"id": p.id, "tipo": p.types, "precio": float(p.prices)}
        for p in productos
    ])
    
    
@app.post("/entradas")
def registrar_entrada():
    data = request.get_json(silent=True) or {}
    placa = str(data.get("placa", "")).upper().strip()
    tipo_id = data.get("tipo_id")

    if not placa or tipo_id is None:
        return error("Debes enviar 'placa' y 'tipo_id'", 422)

    try:
        tipo_id = int(tipo_id)
    except (TypeError, ValueError):
        return error("'tipo_id' debe ser un número entero", 422)

    # Valida el tipo de vehículo por id
    producto = db.session.get(Products, tipo_id)
    if not producto:
        return error("Tipo de vehículo no válido", 400)

    # Regla: una placa no puede tener dos entradas abiertas
    abierto = db.session.query(Registers).filter(
        Registers.plate == placa, Registers.check_out.is_(None)
    ).first()
    if abierto:
        return error("Esa placa ya está dentro del parqueadero", 400)

    registro = Registers(plate=placa, type_id=producto.id)
    db.session.add(registro)
    db.session.commit()
    return jsonify({
        "id": registro.id,
        "placa": registro.plate,
        "entrada": registro.check_in.isoformat(),
    })

@app.post("/salidas/<placa>")
def registrar_salida(placa):
    registro = db.session.query(Registers).filter(
        Registers.plate == placa.upper().strip(), Registers.check_out.is_(None)
    ).first()
    if not registro:
        return error("No hay una entrada abierta para esa placa", 404)

    producto = db.session.get(Products, registro.type_id)
    registro.check_out = datetime.now()
    segundos = (registro.check_out - registro.check_in).total_seconds()
    horas = max(1, ceil(segundos / 3600))   # mínimo 1 hora, la fracción cuenta completa
    registro.price = Decimal(horas) * producto.price
    db.session.commit()
    return jsonify({
        "placa": registro.plate,
        "horas": horas,
        "valor": float(registro.price),
    })

@app.get("/registers")
def listar_registers():
    # /registers?dentro=false para ver también los que ya salieron
    dentro = request.args.get("dentro", "true").lower() != "false"

    q = db.session.query(Registers, Products.types).join(
        Products, Registers.type_id == Products.id
    )
    if dentro:
        q = q.filter(Registers.check_out.is_(None))
    filas = q.order_by(Registers.check_in.desc()).all()

    return jsonify([
        {
            "id": r.id,
            "placa": r.plate,
            "tipo": tipo,
            "entrada": r.check_in.isoformat(),
            "salida": r.check_out.isoformat() if r.check_out else None,
            "valor": float(r.price_) if r.price_ is not None else None,
        }
        for r, tipo in filas
    ])

if __name__ == "__main__":
    app.run(debug=True, port=8000)