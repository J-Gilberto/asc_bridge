from typing import Optional, List
from datetime import datetime
from app.db.local_db import SessionLocal, IDMapping, Device, FaceRecord, PlateRecord, SyncState, GuestRecord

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

    # --- Guest Sync Methods ---
    def get_guest(self, guest_id: str) -> Optional[GuestRecord]:
        db = SessionLocal()
        try:
            return db.query(GuestRecord).filter(GuestRecord.guest_id == guest_id).first()
        finally:
            db.close()

    def upsert_guest_record(self, guest_id: str, nome: str, num_conv: str, dt_ini: datetime, dt_fim: datetime, external_id: Optional[str] = None):
        """Salva ou atualiza um convidado no banco local.
        O external_id é crucial pois será enviado como UniqueID para a catraca.
        """
        db = SessionLocal()
        try:
            guest = db.query(GuestRecord).filter(GuestRecord.guest_id == guest_id).first()
            if guest:
                guest.nome = nome
                guest.num_conv = num_conv
                guest.dt_ini = dt_ini
                guest.dt_fim = dt_fim
                if external_id:
                    guest.external_id = external_id
                guest.last_sync = datetime.utcnow()
            else:
                db.add(GuestRecord(
                    guest_id=guest_id,
                    nome=nome,
                    num_conv=num_conv,
                    dt_ini=dt_ini,
                    dt_fim=dt_fim,
                    external_id=external_id
                ))
            db.commit()
        finally:
            db.close()

    def update_guest_checkin(self, guest_id: str, documento: str, imagem_path: str, hw_numeric_id: str):
        db = SessionLocal()
        try:
            guest = db.query(GuestRecord).filter(GuestRecord.guest_id == guest_id).first()
            if guest:
                guest.documento = documento
                guest.imagem_path = imagem_path
                guest.hw_numeric_id = hw_numeric_id  # Salva o ID real usado no hardware
                guest.status_hardware = 2  # Ativo
                guest.last_sync = datetime.utcnow()
                db.commit()
        finally:
            db.close()

    def get_pending_guests(self) -> List[GuestRecord]:
        """Lista convidados que ainda não fizeram check-in."""
        db = SessionLocal()
        try:
            return db.query(GuestRecord).filter(GuestRecord.status_hardware == 1).all()
        finally:
            db.close()

    def get_expired_guests(self) -> List[GuestRecord]:
        """Busca convidados ativos cujo horário de validade já expirou."""
        db = SessionLocal()
        now = datetime.utcnow()
        try:
            return db.query(GuestRecord).filter(
                GuestRecord.status_hardware == 2,
                GuestRecord.dt_fim < now
            ).all()
        finally:
            db.close()

    def update_guest_status(self, guest_id: str, status: int):
        db = SessionLocal()
        try:
            guest = db.query(GuestRecord).filter(GuestRecord.guest_id == guest_id).first()
            if guest:
                guest.status_hardware = status
                db.commit()
        finally:
            db.close()

    def get_active_checkedin_guests(self) -> List[GuestRecord]:
        """Lista convidados com check-in feito e ainda dentro do prazo de validade."""
        db = SessionLocal()
        now = datetime.utcnow()
        try:
            return db.query(GuestRecord).filter(
                GuestRecord.status_hardware == 2,
                GuestRecord.dt_fim >= now
            ).all()
        finally:
            db.close()

    def update_guest_hw_id(self, guest_id: str, hw_numeric_id: str):
        """Atualiza o ID numérico de hardware para um convidado.
        Chamado pelo Zelador quando re-adiciona convidados ativos com fresh IDs.
        """
        db = SessionLocal()
        try:
            guest = db.query(GuestRecord).filter(GuestRecord.guest_id == guest_id).first()
            if guest:
                guest.hw_numeric_id = hw_numeric_id
                guest.last_sync = datetime.utcnow()
                db.commit()
        finally:
            db.close()

mapping_service = MappingService()
