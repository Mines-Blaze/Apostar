from flask import Flask, request, redirect, session, jsonify, send_file
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = "minhachavesecreta"

# -------- Supabase Config --------
SUPABASE_URL = "https://xiublergzwzffmlsfclo.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."  # sua chave anon/public
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# -------- Inicializar tabela --------
def init_db():
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS usuarios (
        id SERIAL PRIMARY KEY,
        nome TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        senha TEXT NOT NULL,
        saldo DOUBLE PRECISION DEFAULT 0,
        idade INTEGER,
        documento TEXT,
        is_admin BOOLEAN DEFAULT FALSE,
        banido BOOLEAN DEFAULT FALSE
    );
    """
    # Supabase não tem "exec SQL direto" igual sqlite, mas podemos usar query RPC
    try:
        supabase.postgrest.rpc("sql", {"q": create_table_sql}).execute()
    except:
        pass  # se der erro, ignora (pode ser porque já existe)
    
    # Criar seu usuário admin automaticamente
    res = supabase.table("usuarios").select("*").eq("email","fellipe2426@gmail.com").execute()
    if not res.data:
        supabase.table("usuarios").insert({
            "nome": "Fellipe",
            "email": "fellipe2426@gmail.com",
            "senha": "Fellipe2426",
            "idade": 18,
            "documento": "RG1923142885",
            "is_admin": True
        }).execute()

init_db()

# -------- Login --------
@app.route("/login", methods=["POST"])
def login():
    email = request.form["email"]
    senha = request.form["senha"]

    res = supabase.table("usuarios").select("*").eq("email", email).eq("senha", senha).execute()
    usuario = res.data[0] if res.data else None

    if usuario:
        if usuario.get("banido"):
            return "Conta banida!"
        session["usuario_id"] = usuario["id"]
        session["usuario_nome"] = usuario["nome"]
        session["is_admin"] = usuario.get("is_admin", False)
        return redirect("/dashboard")
    return "Email ou senha incorretos!"

# -------- Cadastro --------
@app.route("/cadastro", methods=["POST"])
def cadastro():
    nome = request.form["nome"]
    email = request.form["email"]
    senha = request.form["senha"]
    idade = int(request.form["idade"])
    documento = request.form["documento"]

    if idade < 18:
        return "Você precisa ter 18 anos ou mais."

    res = supabase.table("usuarios").insert({
        "nome": nome,
        "email": email,
        "senha": senha,
        "idade": idade,
        "documento": documento
    }).execute()

    if res.status_code != 201:
        return "Email já cadastrado"

    return redirect("/")

# -------- Dashboard --------
@app.route("/dashboard")
def dashboard():
    if "usuario_id" not in session:
        return redirect("/")
    return send_file("dashboard.html")

# -------- Painel Admin --------
@app.route("/admin")
def admin():
    if not session.get("is_admin"):
        return "Acesso negado"
    
    res = supabase.table("usuarios").select("*").execute()
    usuarios = res.data

    html = """
    <html>
    <head>
    <meta charset='UTF-8'>
    <title>Painel Admin</title>
    <style>
        body { font-family: Arial; background:#1e1e2f; color:#fff; margin:0; padding:20px;}
        table { width:100%; border-collapse: collapse; margin-top:20px;}
        th, td { border:1px solid #555; padding:10px; text-align:center;}
        th { background:#27293d; }
        tr:nth-child(even) { background:#2e2f4a; }
        input { width:80px; padding:5px; border-radius:5px; border:none; text-align:center;}
        button { padding:5px 10px; border:none; border-radius:5px; cursor:pointer; background:#4CAF50; color:#fff;}
        button:hover { background:#45a049; }
    </style>
    </head>
    <body>
    <h1>Painel Admin</h1>
    <table>
    <tr><th>ID</th><th>Nome</th><th>Email</th><th>Saldo</th><th>Idade</th><th>Documento</th><th>Banido</th><th>Ações</th></tr>
    """

    for u in usuarios:
        banido = "Sim" if u.get("banido") else "Não"
        html += f"""
        <tr>
            <td>{u['id']}</td>
            <td>{u['nome']}</td>
            <td>{u['email']}</td>
            <td>
                <form method='POST' action='/admin/alterar_saldo'>
                    <input type='hidden' name='id' value='{u['id']}'>
                    <input type='number' step='0.01' name='saldo' value='{u['saldo']}'>
                    <button type='submit'>Alterar</button>
                </form>
            </td>
            <td>{u['idade']}</td>
            <td>{u['documento']}</td>
            <td>{banido}</td>
            <td>
                <form method='POST' action='/admin/deletar_usuario' onsubmit="return confirm('Tem certeza?');">
                    <input type='hidden' name='id' value='{u['id']}'>
                    <button type='submit'>Deletar</button>
                </form>
                <form method='POST' action='/admin/banir_usuario' onsubmit="return confirm('Tem certeza?');">
                    <input type='hidden' name='id' value='{u['id']}'>
                    <button type='submit'>{'Desbanir' if u.get('banido') else 'Banir'}</button>
                </form>
            </td>
        </tr>
        """

    html += "</table></body></html>"
    return html

# -------- Admin: alterar saldo --------
@app.route("/admin/alterar_saldo", methods=["POST"])
def alterar_saldo():
    if not session.get("is_admin"):
        return "Acesso negado"
    id_usuario = request.form["id"]
    saldo = float(request.form["saldo"])
    supabase.table("usuarios").update({"saldo": saldo}).eq("id", id_usuario).execute()
    return redirect("/admin")

# -------- Admin: deletar usuário --------
@app.route("/admin/deletar_usuario", methods=["POST"])
def deletar_usuario():
    if not session.get("is_admin"):
        return "Acesso negado"
    id_usuario = request.form["id"]
    supabase.table("usuarios").delete().eq("id", id_usuario).execute()
    return redirect("/admin")

# -------- Admin: banir/desbanir usuário --------
@app.route("/admin/banir_usuario", methods=["POST"])
def banir_usuario():
    if not session.get("is_admin"):
        return "Acesso negado"
    id_usuario = request.form["id"]
    user = supabase.table("usuarios").select("banido").eq("id", id_usuario).execute().data[0]
    novo_status = not user.get("banido", False)
    supabase.table("usuarios").update({"banido": novo_status}).eq("id", id_usuario).execute()
    return redirect("/admin")

# -------- Logout --------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# -------- Páginas estáticas --------
@app.route("/")
def index():
    return send_file("index.html")

@app.route("/cadastro.html")
def cadastro_page():
    return send_file("cadastro.html")

# -------- Rodar app --------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
