import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import psycopg2
from psycopg2.pool import SimpleConnectionPool
from dotenv import load_dotenv
from functools import wraps

load_dotenv()

app = Flask(__name__)

API_KEY_SECRET = os.getenv("API_KEY_SECRET")
API_KEY_DADOS = os.getenv("API_KEY_DADOS")
SENHA_MESTRA = os.getenv("SENHA_MESTRA_APP")

CORS(app, resources={r"/*": {
    "origins": "*", 
    "methods": ["GET", "POST", "OPTIONS"],
    "allow_headers": ["Content-Type", "X-API-KEY"]
}})

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "port": int(os.getenv("DB_PORT", 5432)), 
}

pool = SimpleConnectionPool(1, 10, **DB_CONFIG)

def db_getconn():
    return pool.getconn()

def db_putconn(conn):
    pool.putconn(conn)

def dominio_autorizado(origem_request):
    if not origem_request:
        return False
    
    dominio_limpo = origem_request.replace("https://", "").replace("http://", "").split('/')[0]

    conn = db_getconn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM dominios_autorizados WHERE dominio = %s AND ativo = TRUE", 
                (dominio_limpo,)
            )
            return cursor.fetchone() is not None
    except Exception as e:
        print(f"Erro ao consultar domínios: {e}")
        return False
    finally:
        db_putconn(conn)

def validar_origem_cors(origin):
    if not origin:
        return False
    return dominio_autorizado(origin)


CORS(app, resources={r"/registrar": {"origins": "*"}})

@app.route("/registrar", methods=["POST"])
def registrar():
    origem = request.headers.get('Origin') or request.headers.get('Referer')
    
    if not dominio_autorizado(origem):
        print(f"BLOQUEADO POR DOMÍNIO: {origem}")
        return jsonify({"erro": "Origem não autorizada"}), 403

    if request.headers.get("X-API-KEY") != API_KEY_SECRET:
        print("BLOQUEADO POR CHAVE API")
        return jsonify({"erro": "Chave inválida"}), 401

    dados = request.get_json(silent=True) or {}
    url_clicada = dados.get("url")
    url_origem = dados.get("url_origem")
    texto_alt = dados.get("alt") or dados.get("alt_text") or ""

    if not url_clicada:
        return jsonify({"erro": "URL ausente"}), 400

    conn = None
    try:
        conn = db_getconn()
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO contador_links (url, alt_text, url_origem, data_hora)
                VALUES (%s, %s, %s, %s)
                """,
                (str(url_clicada), str(texto_alt), str(url_origem), datetime.now()),
            )
        conn.commit()
        return "", 204
    except Exception as e:
        if conn: conn.rollback()
        print(f"Erro no Banco: {e}")
        return jsonify({"erro": "Erro interno"}), 500
    finally:
        if conn: db_putconn(conn)

@app.route('/relatorio', methods=['GET'])
def relatorio():
    try:
        url_busca = request.args.get('url', '')
        data_inicio = request.args.get('inicio')
        data_fim = request.args.get('fim')

        conn = db_getconn()
        with conn.cursor() as cursor:
                
                query = """
                    SELECT 
                        url, 
                        url_origem, 
                        data_hora, 
                        alt_text,
                        COUNT(*) OVER (PARTITION BY url) as total_cliques_url
                    FROM contador_links 
                    WHERE 1=1
                """
                params = []

                if url_busca:
                    query += " AND url ILIKE %s"
                    params.append(f'%{url_busca}%')

                if data_inicio and data_fim:
                    query += " AND data_hora >= %s AND data_hora <= %s"
                    params.append(f"{data_inicio} 00:00:00")
                    params.append(f"{data_fim} 23:59:59")

                query += " ORDER BY total_cliques_url DESC"

                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                print(f"Linhas encontradas: {len(rows)}")

                resultado = [
                    {
                        "url": row[0], 
                        "origem": row[1], 
                        "hora": row[2].strftime('%d/%m/%Y %H:%M:%S'), 
                        "alt_text": row[3],
                        "cliques_total_url": row[4] 
                    } for row in rows
                ]
                return jsonify(resultado)
    except Exception as e:
        print(f"Erro: {e}")
        return jsonify({"erro": str(e)}), 500
    finally:
        if conn:
            db_putconn(conn)

@app.route("/texto", methods=["GET"]) 
def texto():
    origem = request.headers.get('Origin') or request.headers.get('Referer')
    
    if not dominio_autorizado(origem):
        print(f"!!! BLOQUEIO DOMÍNIO NO GET: {origem}", flush=True)
        return jsonify({"erro": "Origem não autorizada"}), 403

    if request.headers.get("X-API-KEY") != API_KEY_DADOS:
        print(f"!!! BLOQUEIO CHAVE NO GET: {request.headers.get('X-API-KEY')}", flush=True)
        return jsonify({"erro": "Não autorizado"}), 401
    conn = None
    try: 
        alt_busca = request.args.get('alt', '').strip()
        url_busca = request.args.get('url', '').strip().rstrip('/')

        if not alt_busca or not url_busca:
            return jsonify({"erro": "Parâmetros 'alt' e 'url' são obrigatórios"}), 400

        conn = db_getconn()
        with conn.cursor() as cursor:
            
            query = """
                SELECT COUNT(*) 
                FROM contador_links 
                WHERE alt_text = %s AND url_origem LIKE %s
            """

            cursor.execute(query, (alt_busca, f"{url_busca}%"))
            row = cursor.fetchone()

            cliques = row[0] if row else 0

            return jsonify([{
                "alt_text": alt_busca,
                "url_link": url_busca,
                "cliques_total": cliques
            }])
            
    except Exception as e:
       
        print(f"ERRO NO SERVIDOR: {e}")
        return jsonify({"erro": str(e)}), 500
    finally:
        if conn: 
            db_putconn(conn)

@app.route("/api/add-dominio", methods=["POST"])
def add_dominio_api():
    dados = request.get_json()
    dominio = dados.get("dominio", "").lower().strip()
    senha = dados.get("senha")

    if senha != SENHA_MESTRA:
        return jsonify({"erro": "Senha incorreta"}), 401
    
    if not dominio:
        return jsonify({"erro": "Domínio vazio"}), 400

    conn = None
    try:
        conn = db_getconn()
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO dominios_autorizados (dominio, ativo) VALUES (%s, TRUE) ON CONFLICT (dominio) DO NOTHING RETURNING id",
                (dominio,)
            )
            result = cursor.fetchone()
        conn.commit()
        
        if result:
            return jsonify({"message": f"Domínio {dominio} adicionado com sucesso!"})
        else:
            return jsonify({"erro": "Domínio já estava autorizado."}), 400
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"erro": str(e)}), 500
    finally:
        if conn: db_putconn(conn)

@app.route("/health", methods=["GET"])
def health():
    conn = None
    try:
        conn = db_getconn()
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        print(f"Healthcheck fail: {e}")
        return jsonify({"status": "fail"}), 500
    finally:
        if conn:
            db_putconn(conn)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
