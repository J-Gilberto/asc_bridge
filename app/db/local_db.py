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

engine = create_engine(f"sqlite:///{settings.mapping_db_path}", connect_args={"check_same_thread": False})

with engine.connect() as conn:
    conn.execute(text("PRAGMA journal_mode=WAL;"))

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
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
