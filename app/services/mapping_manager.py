from typing import Optional, List
from datetime import datetime
from app.db.local_db import SessionLocal, IDMapping, Device, FaceRecord, PlateRecord, SyncState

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

    # --- Face Sync Methods ---
    def get_face(self, external_id: str) -> Optional[FaceRecord]:
        db = SessionLocal()
        try:
            return db.query(FaceRecord).filter(FaceRecord.external_id == external_id).first()
        finally:
            db.close()

    def update_face_record(self, external_id: str, nome: str, ativo: bool, foto_hash: Optional[str] = None, imagem_path: Optional[str] = None) -> bool:
        db = SessionLocal()
        changed = False
        try:
            face = db.query(FaceRecord).filter(FaceRecord.external_id == external_id).first()
            if face:
                # Mudou se: nome diferente, ativo diferente, ou hash de foto diferente
                if face.nome != nome or face.ativo != ativo or (foto_hash and face.foto_hash != foto_hash):
                    face.nome = nome
                    face.ativo = ativo
                    face.foto_hash = foto_hash if foto_hash else face.foto_hash
                    face.last_sync = datetime.utcnow()
                    if imagem_path:
                        face.imagem_path = imagem_path
                    changed = True
            else:
                db.add(FaceRecord(
                    external_id=external_id, 
                    nome=nome, 
                    ativo=ativo, 
                    foto_hash=foto_hash,
                    imagem_path=imagem_path, 
                    last_sync=datetime.utcnow()
                ))
                changed = True
            
            if changed: db.commit()
            return changed
        finally:
            db.close()

    def get_last_sync(self, service_name: str) -> Optional[datetime]:
        """Obtém o timestamp da última sincronização bem-sucedida."""
        db = SessionLocal()
        try:
            state = db.query(SyncState).filter(SyncState.service_name == service_name).first()
            return state.last_sync if state else None
        finally:
            db.close()

    def update_last_sync(self, service_name: str, last_sync: datetime):
        """Atualiza o timestamp da última sincronização."""
        db = SessionLocal()
        try:
            state = db.query(SyncState).filter(SyncState.service_name == service_name).first()
            if state:
                state.last_sync = last_sync
            else:
                db.add(SyncState(service_name=service_name, last_sync=last_sync))
            db.commit()
        finally:
            db.close()

    def get_all_active_faces(self) -> List[FaceRecord]:
        db = SessionLocal()
        try:
            return db.query(FaceRecord).filter(FaceRecord.ativo == True).all()
        finally:
            db.close()

    def is_face_allowed(self, external_id: str) -> bool:
        db = SessionLocal()
        try:
            face = db.query(FaceRecord).filter(FaceRecord.external_id == external_id).first()
            return face.ativo if face else False
        finally:
            db.close()

    # --- LPR Sync Methods ---
    def get_plate(self, plate: str) -> Optional[PlateRecord]:
        db = SessionLocal()
        try:
            return db.query(PlateRecord).filter(PlateRecord.placa == plate).first()
        finally:
            db.close()

    def update_plate_record(self, plate: str, nome: str, ativo: bool) -> bool:
        db = SessionLocal()
        changed = False
        try:
            record = db.query(PlateRecord).filter(PlateRecord.placa == plate).first()
            if record:
                if record.nome != nome or record.ativo != ativo:
                    record.nome = nome
                    record.ativo = ativo
                    record.last_sync = datetime.utcnow()
                    changed = True
            else:
                db.add(PlateRecord(placa=plate, nome=nome, ativo=ativo, last_sync=datetime.utcnow()))
                changed = True
            
            if changed: db.commit()
            return changed
        finally:
            db.close()

    def is_plate_allowed(self, plate: str) -> bool:
        db = SessionLocal()
        try:
            record = db.query(PlateRecord).filter(PlateRecord.placa == plate).first()
            return record.ativo if record else False
        finally:
            db.close()

mapping_service = MappingService()
