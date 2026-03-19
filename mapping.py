from sqlalchemy import Column, String, Integer, DateTime, UniqueConstraint
from typing import Optional
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, text
from datetime import datetime
from config import settings

# Configuração do banco de dados usando SQLAlchemy
Base = declarative_base()

# Tabela que mapeia o ID da Câmera com o ID do sistema ASC Club
class IDMapping(Base):
    __tablename__ = "id_mapping"
    id = Column(Integer, primary_key=True, autoincrement=True)
    reader_internal_id = Column(String, nullable=False) # ID gerado pela câmera
    equipment_id = Column(String, nullable=False)       # IP ou Nome da Câmera
    asc_club_id = Column(String, nullable=False)        # ID do Sócio no Clube (externalId)
    
    # Garante que não existam registros duplicados para a mesma pessoa na mesma câmera
    __table_args__ = (UniqueConstraint('reader_internal_id', 'equipment_id', name='_internal_eq_uc'),)

# Tabela para controlar o horário da última sincronização
class SyncState(Base):
    __tablename__ = "sync_state"
    service_name = Column(String, primary_key=True)
    last_sync = Column(DateTime, default=datetime.utcnow)

# Tabela para cadastrar as câmeras (dispositivos)
class Device(Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ip = Column(String, unique=True, nullable=False)    # Endereço IP da câmera
    name = Column(String, nullable=False)               # Nome amigável (ex: Entrada)
    device_type = Column(String, default="FACIAL")      # Tipo (sempre FACIAL neste caso)
    equipment_id = Column(String, nullable=True)        # ID físico do equipamento

engine = create_engine(f"sqlite:///{settings.mapping_db_path}", connect_args={"check_same_thread": False})
# Configure WAL mode for concurrency
with engine.connect() as conn:
    conn.execute(text("PRAGMA journal_mode=WAL;"))

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Seed inicial dos 4 IPs fornecidos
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
            
            # Seed de Mapeamento de Teste (João Gilberto)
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

class MappingService:
    def get_asc_id(self, internal_id: str, equipment_id: str) -> Optional[str]:
        db = SessionLocal()
        try:
            mapping = db.query(IDMapping).filter(
                IDMapping.reader_internal_id == internal_id,
                IDMapping.equipment_id == equipment_id
            ).first()
            return mapping.asc_club_id if mapping else None
        finally:
            db.close()

    def update_mapping(self, internal_id: str, equipment_id: str, asc_id: str):
        db = SessionLocal()
        try:
            mapping = db.query(IDMapping).filter(
                IDMapping.reader_internal_id == internal_id,
                IDMapping.equipment_id == equipment_id
            ).first()
            if mapping:
                mapping.asc_club_id = asc_id
            else:
                db.add(IDMapping(
                    reader_internal_id=internal_id,
                    equipment_id=equipment_id,
                    asc_club_id=asc_id
                ))
            db.commit()
        finally:
            db.close()

    def get_device_by_ip(self, ip: str) -> Optional[Device]:
        db = SessionLocal()
        try:
            return db.query(Device).filter(Device.ip == ip).first()
        finally:
            db.close()

    def delete_mapping(self, internal_id: str, equipment_id: str):
        db = SessionLocal()
        try:
            db.query(IDMapping).filter(
                IDMapping.reader_internal_id == internal_id,
                IDMapping.equipment_id == equipment_id
            ).delete()
            db.commit()
        finally:
            db.close()

    def clear_all_mappings(self):
        db = SessionLocal()
        try:
            db.query(IDMapping).delete()
            db.commit()
        finally:
            db.close()

mapping_service = MappingService()
