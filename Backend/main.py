from datetime import datetime
from decimal import Decimal
from math import ceil

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, Column, Integer, String, DateTime, Numeric, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# --- Conexión (XAMPP: usuario root, sin contraseña) ---
DATABASE_URL = "mysql+pymysql://root:@localhost:3306/bomberos_project"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# clases de la base de datos
class Products(Base):
    __tablename__ = "Products"
    id = Column(Integer, primary_key=True)
    types = Column(String(20), unique=True, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)

class Registers(Base):
    __tablename__ = "Registers"
    id = Column(Integer, primary_key=True)
    plate = Column(String(10), nullable=False, index=True)
    type_id = Column(Integer, ForeignKey("Products.id"), nullable=False)
    check_in = Column(DateTime, nullable=False, default=datetime.now)
    check_out = Column(DateTime, nullable=True)
    price = Column(Numeric(10, 2), nullable=True)
    users_id = Column(Integer, nullable=True)

#inicio de la app

app = FastAPI(title="API Parqueadero")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

#inicia la sesion para la conexion a la base de datos

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ingreso de datos para registrar entrada
class EntradaIn(BaseModel):
    placa: str
    tipo: str          

#  Endpoint productos
@app.get("/Products")
def listar_Products(db: Session = Depends(get_db)):
    return db.query(Products).all()

# Endpoint entradas
@app.post("/entradas")
def registrar_entrada(data: EntradaIn, db: Session = Depends(get_db)):
    placa = data.placa.upper().strip()

    Products = db.query(Products).filter(Products.tipo == data.tipo.lower().strip()).first()
    if not Products:
        raise HTTPException(400, "Tipo de vehículo no válido")

    # Regla: una placa no puede tener dos entradas abiertas
    abierto = db.query(registers).filter(
        registers.placa == placa, registers.salida.is_(None)
    ).first()
    if abierto:
        raise HTTPException(400, "Esa placa ya está dentro del parqueadero")

    registers = registers(placa=placa, tipo_id=Products.id)
    db.add(registers)
    db.commit()
    db.refresh(registers)
    return {"id": registers.id, "placa": registers.placa, "entrada": registers.entrada}


# Endpoint salidas
@app.post("/salidas/{placa}")
def registrar_salida(placa: str, db: Session = Depends(get_db)):
    registers = db.query(registers).filter(
        registers.placa == placa.upper().strip(), registers.salida.is_(None)
    ).first()
    if not registers:
        raise HTTPException(404, "No hay una entrada abierta para esa placa")

    Products = db.query(Products).get(registers.tipo_id)
    registers.salida = datetime.now()
    segundos = (registers.salida - registers.entrada).total_seconds()
    horas = max(1, ceil(segundos / 3600))        # mínimo 1 hora, fracción cuenta completa
    registers.valor = Decimal(horas) * Products.valor_hora
    db.commit()
    return {"placa": registers.placa, "horas": horas, "valor": float(registers.valor)}

'''
@app.get("/registers")
def listar_registers(dentro: bool = True, db: Session = Depends(get_db)):
    q = db.query(registers, Products.tipo).join(Products, registers.tipo_id == Products.id)
    if dentro:
        q = q.filter(registers.salida.is_(None))
    filas = q.order_by(registers.entrada.desc()).all()
    return [
        {
            "id": r.id, "placa": r.placa, "tipo": tipo,
            "entrada": r.entrada, "salida": r.salida,
            "valor": float(r.valor) if r.valor is not None else None,
        }
        for r, tipo in filas
    ]
   
'''
