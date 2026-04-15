import sqlite3

def patch_db():
    conn = sqlite3.connect('mappings.db')
    cursor = conn.cursor()
    
    # 1. Adicionar foto_hash
    try:
        cursor.execute("ALTER TABLE face_records ADD COLUMN foto_hash TEXT;")
        print("Coluna foto_hash adicionada.")
    except sqlite3.OperationalError:
        print("Coluna foto_hash já existia.")

    # 2. Criar sync_state
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sync_state (
                service_name TEXT PRIMARY KEY,
                last_sync DATETIME
            );
        ''')
        print("Tabela sync_state criada.")
    except Exception as e:
        print(f"Erro ao criar sync_state: {e}")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    patch_db()
