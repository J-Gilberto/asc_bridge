import asyncio
import logging
import base64
import os
import requests
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any
from app.services.asc_client import asc_client
from app.services.mapping_manager import mapping_service
from app.core.config import settings

logger = logging.getLogger("asc-bridge")

def get_stable_numeric_id(external_id: str) -> str:
    """Gera um ID numérico determinístico baseado no external_id.
    Isso evita IDs aleatórios (hash) que causam duplicidade no hardware.
    Retorna uma string numérica de 6 a 9 dígitos.
    """
    if not external_id:
        return "999999"
    
    # Se já for numérico (ex: internalId), limpa caracteres e usa
    import re
    numeric_only = re.sub(r'[^0-9]', '', str(external_id))
    if numeric_only and len(numeric_only) >= 4:
        # Garante que não ultrapasse o limite de PersonID/UniqueID (que costuma ser int32)
        return numeric_only[:9]

    # Para IDs alfa (ex: V123, Jony), gera um hash estável
    m = hashlib.md5(str(external_id).encode())
    # Pega os primeiros 7 bytes do md5 e converte para int
    # 2^24 é ~16 milhões, cabe em 8 dígitos e no int turnstile
    val = int(m.hexdigest()[:7], 16)
    return str(100000 + (val % 899999))

def delete_face_from_device(ip: str, numeric_id: str, external_id: str = None) -> bool:
    """
    Estratégia Oficial (Doc 9.18.10):
    1. Busca o ID real se external_id for fornecido.
    2. Deleta usando PUT /FaceGroup/DeletePersonList com XML ForceDel.
    """
    auth = (settings.device_user, settings.device_pass)
    headers = {'Content-Type': 'application/xml'}
    success = False

    # 1. BUSCA (Discovery)
    targets = [] # Lista de {person_id, unique_id} para deletar
    
    if external_id:
        url_busca = f"http://{ip}/FaceGroup/1/PersonInfoList?ExternalID={external_id}"
        try:
            resp = requests.get(url_busca, auth=auth, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                for person in data.get("PersonInfoList", []):
                    targets.append({"PersonID": person.get("PersonID")})
        except: pass

    # Sempre tenta o numeric_id calculado como backup (via UniqueID)
    if not targets:
        targets.append({"UniqueID": numeric_id})

    # 2. DELEÇÃO OFICIAL (Doc 9.18.10) - INTELIGÊNCIA DUAL
    url_del = f"http://{ip}/FaceGroup/DeletePersonList"
    
    for target in targets:
        # Se external_id (string) foi fornecido, usamos ele no UniqueID.
        # Caso contrário, usamos o numeric_id.
        uid_to_send = external_id if external_id else numeric_id
        
        person_id_tag = f"<PersonID>{target['PersonID']}</PersonID>" if "PersonID" in target else ""
        unique_id_tag = f"<UniqueID>{uid_to_send}</UniqueID>"
        
        xml_payload = f"""<PersonInfoList>
    <PersonInfo>
        <GroupID>2</GroupID>
        {person_id_tag}
        {unique_id_tag}
        <IsDeletePicture>true</IsDeletePicture>
        <ForceDel>true</ForceDel>
    </PersonInfo>
</PersonInfoList>"""

        try:
            logger.info(f"[HARDWARE] Enviando deleção DUAL para {url_del} (PersonID: {target.get('PersonID')}, UniqueID: {uid_to_send})")
            resp = requests.put(url_del, auth=auth, data=xml_payload, headers=headers, timeout=5)
            logger.info(f"[HARDWARE] Resposta deleção DUAL: HTTP {resp.status_code}")
            if resp.status_code in [200, 204]:
                success = True
        except Exception as e:
            logger.error(f"Erro na deleção DUAL: {e}")

    return success

def generate_fresh_hw_id() -> str:
    """Gera um ID numérico único por sessão de check-in baseado em timestamp.
    
    Evita o erro 4200 (ID já existe) ao garantir que cada check-in
    usa um ID que nunca foi registrado anteriormente no firmware.
    """
    import time
    val = int(hashlib.md5(str(time.time()).encode()).hexdigest()[:8], 16)
    return str(100000 + (val % 899999))

def push_face_to_hardware(external_id: str, nome: str, photo_path: str, is_allowed: bool, hw_id_override: Optional[str] = None) -> bool:
    """Envia rosto para o hardware AlphaDigi.
    
    Estratégia Definitiva:
    1. Usa hw_id_override se fornecido (ID único por check-in, evita 4200).
    2. Caso contrário, calcula ID numérico estável.
    3. Adiciona ao grupo correto sem depender de delete individual.
    """
    if not photo_path or not os.path.exists(photo_path):
        logger.error(f"[HARDWARE] Arquivo de foto não encontrado para {nome}")
        return False

    # MAPEAMENTO CORRETO DOS GRUPOS (confirmado via interface web do hardware):
    # Grupo 1 = GrupoDesvinculados  (convidados expirados / sem vínculo)
    # Grupo 2 = GrupoListaBranca    (convidados ativos / acesso permitido)
    # Grupo 3 = GrupoListaNegra     (bloqueio permanente - não usado por convidados)
    group_id = 2 if is_allowed else 1
    success_any = False
    # === DETERMINAR IDs (Numérico vs String) ===
    # numeric_id: Usado no PersonID dentro do hardware (Obrigatório ser número).
    # unique_id: Usado no UniqueID dentro do hardware (Pode ser alfanumérico como "D1337").
    # A AlphaDigi prioriza o UniqueID para identificação, mas exige o PersonID.
    numeric_id = hw_id_override if hw_id_override else get_stable_numeric_id(external_id)
    unique_id = numeric_id # Valor padrão caso não tenha identificador externo

    # Busca o registro no banco local para pegar o external_id real (ex: 'V-123' ou 'D-456')
    guest_record = mapping_service.get_guest(external_id)
    if guest_record and guest_record.external_id:
        unique_id = guest_record.external_id
    elif not external_id.startswith("V"): # Caso seja um sócio/pessoa comum que já tenha ID alfanumérico
        unique_id = external_id

    with open(photo_path, "rb") as img:
        img_bytes = img.read()

    # Campos que serão enviados no multipart/form-data para a catraca
    data = {
        'UniqueID':             unique_id,    # Identificador alfanumérico (O mais importante)
        'PersonID':             numeric_id,    # Identificador numérico interno
        'Name':                 nome,          # Nome que aparece no visor
        'PassPermissionEnable': 'true',        # Habilita permissão de passagem
        'GroupID':              str(group_id), # 2 = Lista Branca, 1 = Desvinculados
    }

    # === CONTROLE DE ACESSO AUTÔNOMO DIRETO NO HARDWARE ===
    # Se o convite tiver data de início e fim, o hardware controla o horário sozinho.
    if guest_record and guest_record.dt_ini and guest_record.dt_fim:
        data['ValidTimeEnable'] = 'true'
        data['ValidBeginTime'] = guest_record.dt_ini.strftime("%Y-%m-%d %H:%M:%S")
        data['ValidEndTime'] = guest_record.dt_fim.strftime("%Y-%m-%d %H:%M:%S")

    files = {'file': (f'{numeric_id}.jpeg', img_bytes, 'image/jpeg')}

    for ip in settings.get_cameras_list():
        try:
            logger.info(f"[HARDWARE] Sincronizando {nome} (PersonID: {numeric_id}, UniqueID: {unique_id}) em {ip} (Grupo: {group_id})")
            auth = (settings.device_user, settings.device_pass)

            # Etapa 1: Limpeza Preventiva (Dual Delete)
            # Enviamos uma deleção usando tanto o PersonID quanto o UniqueID antes de cadastrar.
            # Isso resolve o Erro -1 (falha ao atualizar) e evita o Erro 4203 (ID já existe).
            # Garante que o usuário será inserido como "novo" no grupo correto.
            delete_face_from_device(ip, numeric_id, external_id=unique_id)

            # Etapa 2: Adição/Sincronização
            # Agora com o terreno limpo, enviamos a foto e os dados.
            url_add = f"http://{ip}/FaceGroup/AddPersonInfoAndFaceImage"
            resp = requests.post(url_add, data=data, files=files, auth=auth, timeout=15)

            if resp.status_code == 200 and "<statusCode>0</statusCode>" in resp.text:
                logger.info(f"[HARDWARE] ✅ {ip}: {nome} sincronizado com sucesso.")
                success_any = True
            else:
                logger.error(f"[HARDWARE] ❌ {ip}: Falha ao adicionar {nome}: {resp.text[:200]}")

        except requests.exceptions.ConnectionError:
            logger.error(f"[HARDWARE] ❌ {ip}: Catraca offline ou conexão recusada.")
        except Exception as e:
            logger.error(f"[HARDWARE] ❌ {ip}: Erro inesperado: {e}")

    return success_any


def get_image_hash(b64_data: str) -> str:
    """Calcula o MD5 do conteúdo base64 para detectar mudanças."""
    if not b64_data: return ""
    return hashlib.md5(b64_data.encode()).hexdigest()

def save_photo(external_id: str, b64_data: str) -> Optional[str]:
    """Decodes base64, converte para JPEG real com Pillow e salva em disco."""
    if not b64_data:
        return None
    try:
        from PIL import Image
        import io

        os.makedirs(settings.faces_cache_path, exist_ok=True)
        filepath = os.path.join(settings.faces_cache_path, f"{external_id}.jpeg")

        if "," in b64_data:
            b64_data = b64_data.split(",")[1]

        raw_bytes = base64.b64decode(b64_data)
        img = Image.open(io.BytesIO(raw_bytes))

        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        elif img.mode != "RGB":
            img = img.convert("RGB")

        img.save(filepath, format="JPEG", quality=90)
        return filepath
    except Exception as e:
        logger.error(f"Erro ao salvar foto de {external_id}: {e}")
        return None

def process_member_delta(reg: Dict[str, Any]) -> bool:
    """Processa um único registro de alteração de sócio."""
    try:
        external_id = reg.get("externalId") or reg.get("internalId")
        nome = reg.get("nome")
        
        ativo_face = reg.get("ativo_face", True)
        ativo_acesso = reg.get("ativo_acesso", True)
        adimplente = reg.get("adimplente", True)
        is_allowed = bool(ativo_face and ativo_acesso and adimplente)
        
        b64_photo = reg.get("imagemBase64")
        local_record = mapping_service.get_face(external_id)
        new_hash = get_image_hash(b64_photo) if b64_photo else None
        
        needs_hardware_push = False
        
        if not local_record:
            logger.info(f"[NEW] Registrando novo sócio: {nome} ({external_id})")
            needs_hardware_push = True
        else:
            if local_record.ativo != is_allowed:
                needs_hardware_push = True
            if new_hash and local_record.foto_hash != new_hash:
                needs_hardware_push = True

        if needs_hardware_push:
            photo_path = None
            if b64_photo:
                photo_path = save_photo(external_id, b64_photo)
            elif local_record:
                photo_path = local_record.imagem_path

            success = push_face_to_hardware(external_id, nome, photo_path, is_allowed)
            
            if success:
                mapping_service.update_face_record(
                    external_id=external_id,
                    nome=nome,
                    ativo=is_allowed,
                    foto_hash=new_hash or (local_record.foto_hash if local_record else None),
                    imagem_path=photo_path
                )
                return True
        return False
    except Exception as e:
        logger.error(f"Erro ao processar delta de sócio: {e}")
        return False


async def run_sync_faces():
    """Background loop for incremental face sync."""
    logger.info(f"Starting INCREMENTAL FACES sync loop ({settings.sync_interval_seconds}s)")
    while True:
        try:
            last_sync_dt = mapping_service.get_last_sync("faces")
            desde = last_sync_dt.strftime("%Y-%m-%dT%H:%M:%S") if last_sync_dt else None
            
            response_data = await asc_client.sync_faces(desde=desde)
            
            if response_data.get("success"):
                data = response_data.get("data", {})
                registros = data.get("registros", [])
                total = data.get("totalRegistros", 0)
                proximo_desde = data.get("ate")
                
                if total > 0:
                    logger.info(f"[SYNC] Processando {total} alterações de sócios...")
                    for reg in registros:
                        await process_member_delta(reg)
                
                if proximo_desde:
                    try:
                        clean_ts = proximo_desde.split(".")[0].replace("Z", "")
                        new_sync_dt = datetime.strptime(clean_ts, "%Y-%m-%dT%H:%M:%S")
                        mapping_service.update_last_sync("faces", new_sync_dt)
                    except Exception: pass
            else:
                logger.error(f"[SYNC] Erro API Faces: {response_data.get('message')}")

        except Exception as e:
            logger.error(f"Critical error in sync faces loop: {e}")
        
        await asyncio.sleep(settings.sync_interval_seconds)

async def run_sync_plates():
    """Background loop for incremental plate (LPR) sync."""
    logger.info(f"Starting INCREMENTAL PLATES sync loop ({settings.sync_interval_seconds * 2}s)")
    while True:
        try:
            last_sync_dt = mapping_service.get_last_sync("plates")
            desde = last_sync_dt.strftime("%Y-%m-%dT%H:%M:%S") if last_sync_dt else None
            response_data = await asc_client.sync_lpr(desde=desde)
            
            if response_data.get("success"):
                data = response_data.get("data", {})
                registros = data.get("registros", [])
                proximo_desde = data.get("ate")
                
                for item in registros:
                    placa = item.get("placa")
                    if placa:
                        mapping_service.update_plate_record(
                            plate=placa, 
                            nome=item.get("nome", "Sócio"), 
                            ativo=item.get("ativo", True)
                        )
                
                if proximo_desde:
                    try:
                        clean_ts = proximo_desde.split(".")[0].replace("Z", "")
                        new_sync_dt = datetime.strptime(clean_ts, "%Y-%m-%dT%H:%M:%S")
                        mapping_service.update_last_sync("plates", new_sync_dt)
                    except Exception: pass
            else:
                logger.error(f"[LPR] Erro API Plates: {response_data.get('message')}")

        except Exception as e:
            logger.error(f"Critical error in sync plates loop: {e}")
        
        await asyncio.sleep(settings.sync_interval_seconds * 2)

async def run_sync_convites():
    """Loop para sincronizar a lista de convidados do dia."""
    logger.info("Starting GUEST SYNC loop (120s)")
    while True:
        try:
            # Resilience: Try/Catch para não derrubar o worker se a API do Cabanga der 500
            try:
                response = await asc_client.get_convites()
            except Exception as api_err:
                logger.error(f"[GUESTS] API Falhou (Conexão): {api_err}")
                await asyncio.sleep(120)
                continue

            if response.get("success"):
                convites = response.get("data", [])
                
                # Se a API retornou uma string em vez de lista, tentar fazer o parse
                if isinstance(convites, str):
                    import ast, json
                    try:
                        # Tenta JSON normal
                        convites = json.loads(convites)
                    except json.JSONDecodeError:
                        try:
                            # Tenta parsear como string de um dicionário/lista python (aspas simples)
                            convites = ast.literal_eval(convites)
                        except Exception:
                            logger.info(f"[GUESTS] Mensagem da API imparseável: {convites[:200]}")
                            convites = []

                if not isinstance(convites, list):
                    logger.info(f"[GUESTS] Formato inesperado na API: tipo {type(convites)}")
                    convites = []

                logger.info(f"[GUESTS] Sincronizando {len(convites)} convites...")
                
                for c in convites:
                    if not isinstance(c, dict):
                        continue

                    # guest_id: ID de controle interno (ex: V123)
                    guest_id = str(c.get("idVisitante") or c.get("externalId"))
                    if not guest_id.startswith("V"): 
                        guest_id = f"V{guest_id}"

                    # external_id_asc: O ID alfanumérico que o usuário quer (ex: D1337)
                    external_id_asc = str(c.get("externalId", ""))

                    try:
                        dt_ini = datetime.fromisoformat(c.get("dtIniVal").replace("Z", ""))
                        dt_fim = datetime.fromisoformat(c.get("dtFimVal").replace("Z", ""))
                        
                        mapping_service.upsert_guest_record(
                            guest_id=guest_id,
                            nome=c.get("nome"),
                            num_conv=c.get("numConv"),
                            dt_ini=dt_ini,
                            dt_fim=dt_fim,
                            external_id=external_id_asc
                        )
                    except Exception as e:
                        logger.error(f"[GUESTS] Erro no formato de data {guest_id}: {e}")
            else:
                logger.warning(f"[GUESTS] Aguardando servidor ASC (API retornou erro {response.get('message')}). Tentará novamente em breve.")

        except Exception as e:
            logger.warning(f"[GUESTS] Servidor ASC indisponível no momento: {e}")
        
        await asyncio.sleep(120)

async def run_expiration_watcher():
    """Zelador: Remove convidados expirados movendo para o Grupo 1.
    
    A estratégia aqui é atualizar o registro da face mandando a mesma foto
    e o mesmo PersonID, porém com GroupID=1 (Desvinculados).
    Desta forma a pessoa perde o acesso, sem necessitar um Wipe destrutivo do Grupo 2.
    """
    logger.info("Starting GUEST EXPIRATION WATCHER loop (60s)")
    while True:
        try:
            expired_guests = mapping_service.get_expired_guests()
            if not expired_guests:
                await asyncio.sleep(60)
                continue

            logger.info(f"[ZELADOR] ♻️ Consolidando {len(expired_guests)} convidado(s) expirado(s).")

            for guest in expired_guests:
                logger.info(f"[ZELADOR] ⏰ Expirando e movendo para Grupo 1: {guest.nome} ({guest.guest_id})")
                
                # NOVO: Agora usa Limpeza Profunda com ExternalID
                success_all = True
                for ip in settings.get_cameras_list():
                    if not delete_face_from_device(ip, guest.hw_numeric_id, guest.external_id):
                        success_all = False
                
                if success_all:
                    mapping_service.update_guest_status(guest.guest_id, 4)  # 4 = expirado/removido
                    logger.info(f"[ZELADOR] ✅ {guest.nome} removido do hardware com sucesso.")
                else:
                    logger.error(f"[ZELADOR] ❌ Falha ao apagar {guest.nome} totalmente. Tentará novamente.")

        except Exception as e:
            logger.error(f"Critical error in zelador loop: {e}")
            
        await asyncio.sleep(60)


async def wipe_hardware_group(group_id: int) -> bool:
    """Limpeza absoluta de um grupo em todas as catracas.
    Usa o endpoint específico de deleção de grupo absoluto.
    """
    xml_payload = f"""<?xml version="1.0" encoding="utf-8"?>
<DeleteSpecificGroupItems Version="1.0">
    <GroupID>{group_id}</GroupID>
    <IsAbsoluteDelete>true</IsAbsoluteDelete>
</DeleteSpecificGroupItems>
"""
    success_all = True
    for ip in settings.get_cameras_list():
        try:
            logger.warning(f"[CLEANUP] Iniciando limpeza ABSOLUTA do Grupo {group_id} em {ip}")
            url = f"http://{ip}/FaceGroup/1/DeleteSpecificGroupIDItems"
            auth = (settings.device_user, settings.device_pass)
            resp = requests.put(url, auth=auth, data=xml_payload.encode('utf-8'), timeout=15)
            
            if resp.status_code == 200:
                logger.info(f"[CLEANUP] ✅ Grupo {group_id} limpo com sucesso no IP {ip}")
            else:
                logger.error(f"[CLEANUP] ❌ Falha ao limpar Grupo {group_id} no IP {ip}: {resp.text[:200]}")
                success_all = False
        except Exception as e:
            logger.error(f"[CLEANUP] ❌ Erro em {ip}: {e}")
            success_all = False
    return success_all

async def run_nightly_cleanup_worker():
    """Zelador da Madrugada: Limpeza absoluta do Grupo 1 (GrupoDesvinculados).
    
    Grupo 1 acumula convidados expirados ao longo do dia.
    A limpeza garante que o hardware não encha de registros obsoletos.
    """
    logger.info(f"Starting MASTER CLEANUP worker (Debug Interval: {settings.debug_cleanup_interval}m)")
    
    last_debug_cleanup = datetime.now()
    
    while True:
        try:
            now = datetime.now()
            
            # MODO TESTE: Limpeza a cada N minutos
            if settings.debug_cleanup_interval > 0:
                delta = (now - last_debug_cleanup).total_seconds() / 60
                if delta >= settings.debug_cleanup_interval:
                    logger.warning(f"[CLEANUP] 🧪 MODO TESTE: Disparando limpeza master (Intervalo: {settings.debug_cleanup_interval}m)")
                    await wipe_hardware_group(1)  # Limpa Grupo 1 (Desvinculados)
                    last_debug_cleanup = now
            
            # MODO PRODUÇÃO: Limpeza às 00:00 (meia-noite)
            else:
                if now.hour == 0 and now.minute == 0:
                    last_cleanup = mapping_service.get_last_sync("hardware_cleanup")
                    if not last_cleanup or last_cleanup.date() < now.date():
                        logger.warning("🌙 [CLEANUP] Meia-noite: Limpeza absoluta do Grupo 1 (Desvinculados)")
                        if await wipe_hardware_group(1):  # Limpa Grupo 1 (Desvinculados)
                            mapping_service.update_last_sync("hardware_cleanup", now)
                            
        except Exception as e:
            logger.error(f"Error in cleanup worker: {e}")
        
        await asyncio.sleep(60)
