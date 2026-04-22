from sqlalchemy import Column, String, Integer, DateTime, UniqueConstraint, Boolean, create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from app.core.config import settings

Base = declarative_base()

class IDMapping(Base):
    __tablename__ = "id_mapping"
    id = Column(Integer, primary_key=True, autoincrement=True)
    reader_internal_id = Column(String, nullable=False)
    equipment_id = Column(String, nullable=False)
    asc_club_id = Column(String, nullable=False)
    
    __table_args__ = (UniqueConstraint('reader_internal_id', 'equipment_id', name='_internal_eq_uc'),)

class SyncState(Base):
    __tablename__ = "sync_state"
    service_name = Column(String, primary_key=True)
    last_sync = Column(DateTime, default=datetime.utcnow)

class Device(Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ip = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    equipment_id = Column(String, nullable=True)
    device_type = Column(String, default="FACIAL")

class FaceRecord(Base):
    __tablename__ = "face_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    external_id = Column(String, unique=True, nullable=False)
    nome = Column(String, nullable=False)
    ativo = Column(Boolean, default=True)
    foto_hash = Column(String, nullable=True)  # MD5 checksum da imagem base64
    imagem_path = Column(String, nullable=True)
    last_sync = Column(DateTime, default=datetime.utcnow)

    def get_access_message(self) -> str:
        return "Acesso permitido" if self.ativo else "Acesso negado, procurar portaria"

class PlateRecord(Base):
    __tablename__ = "plate_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    placa = Column(String, unique=True, nullable=False)
    nome = Column(String, nullable=False)
    ativo = Column(Boolean, default=True)
    last_sync = Column(DateTime, default=datetime.utcnow)

    def get_access_message(self) -> str:
        return f"Veículo {self.placa} liberado" if self.ativo else f"Veículo {self.placa} bloqueado"

class GuestRecord(Base):
    __tablename__ = "guest_records"
    id = Column(Integer, primary_key=True, autoincrement=True)
    guest_id = Column(String, unique=True, nullable=False)  # ID Único do Bridge (ex: DEBUG_D1, ou D1)
    external_id = Column(String, nullable=True)           # ID Alfanumérico da ASC (ex: 'V-1337', 'D-999')
    hw_numeric_id = Column(String, nullable=True)         # ID Numérico gerado para o hardware (PersonID)
    num_conv = Column(String, nullable=True)
    nome = Column(String, nullable=False)
    documento = Column(String, nullable=True)
    dt_ini = Column(DateTime, nullable=False)
    dt_fim = Column(DateTime, nullable=False)
    status_hardware = Column(Integer, default=1)  # 1:Pendente, 2:Check-in OK (G2), 4:Expirado
    imagem_path = Column(String, nullable=True)
    hw_numeric_id = Column(String, nullable=True)  # ID numérico atual no hardware (muda por check-in)
    external_id = Column(String, nullable=True) # ID alfanumérico original do ASC (ex: D1337)
    last_sync = Column(DateTime, default=datetime.utcnow)

engine = create_engine(f"sqlite:///{settings.mapping_db_path}", connect_args={"check_same_thread": False})

with engine.connect() as conn:
    conn.execute(text("PRAGMA journal_mode=WAL;"))

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Migração segura: adiciona nova coluna se não existir (ALTER TABLE idempotente)
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE guest_records ADD COLUMN hw_numeric_id TEXT"))
            conn.commit()
        except Exception:
            pass  # Coluna já existe, tudo bem
            
        try:
            conn.execute(text("ALTER TABLE guest_records ADD COLUMN external_id TEXT"))
            conn.commit()
        except Exception:
            pass  # Coluna já existe, tudo bem
    
    db = SessionLocal()
    try:
        if db.query(Device).count() == 0:
            initial_ips = [
                ("192.168.10.200", "Face 1"),
                ("192.168.10.201", "Face 2"),
                ("192.168.10.202", "Face 3"),
                ("192.168.10.203", "Face 4"),
            ]
            for ip, name in initial_ips:
                db.add(Device(ip=ip, name=name, device_type="FACIAL", equipment_id=ip))
            
            test_mappings = [
                ("43", "192.168.10.200", "JOAO_GILBERTO_ASC"),
                ("49", "192.168.10.201", "JOAO_GILBERTO_ASC"),
                ("48", "192.168.10.202", "JOAO_GILBERTO_ASC"),
                ("45", "192.168.10.203", "JOAO_GILBERTO_ASC"),
            ]
            for internal, eq_id, asc_id in test_mappings:
                db.add(IDMapping(reader_internal_id=internal, equipment_id=eq_id, asc_club_id=asc_id))
            db.commit()
    finally:
        db.close()
