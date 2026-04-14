from flask import Flask, request, redirect, url_for, render_template_string, flash
import sqlite3
from datetime import datetime
from pathlib import Path

app = Flask(__name__)
app.secret_key = "op-producao-segura"
DB_PATH = Path("op_producao.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            unidade TEXT NOT NULL DEFAULT 'un',
            criado_em TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS formulas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_final TEXT NOT NULL,
            insumo_nome TEXT NOT NULL,
            qtd_por_unidade REAL NOT NULL,
            unidade TEXT NOT NULL,
            criado_em TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS estoque (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_nome TEXT NOT NULL UNIQUE,
            quantidade REAL NOT NULL DEFAULT 0,
            unidade TEXT NOT NULL,
            atualizado_em TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_op TEXT NOT NULL UNIQUE,
            produto_final TEXT NOT NULL,
            quantidade_planejada REAL NOT NULL,
            status TEXT NOT NULL,
            observacao TEXT,
            criado_em TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS op_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            op_id INTEGER NOT NULL,
            item_nome TEXT NOT NULL,
            quantidade_necessaria REAL NOT NULL,
            unidade TEXT NOT NULL,
            separado INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (op_id) REFERENCES ops(id)
        )
        """
    )

    conn.commit()

    # Estoque inicial de exemplo
    exemplos = [
        ("Frasco Reparador 60ml", 50000, "un"),
        ("Válvula Spray Preta", 50000, "un"),
        ("Tampa Transparente", 50000, "un"),
        ("Rótulo Reparador", 50000, "un"),
        ("Essência Base", 2500, "L"),
    ]

    for nome, quantidade, unidade in exemplos:
        cur.execute(
            """
            INSERT INTO estoque (item_nome, quantidade, unidade, atualizado_em)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(item_nome) DO NOTHING
            """,
            (nome, quantidade, unidade, now()),
        )

    # Fórmula exemplo
    formula_exemplo = [
        ("Reparador Capilar 60ml", "Frasco Reparador 60ml", 1, "un"),
        ("Reparador Capilar 60ml", "Válvula Spray Preta", 1, "un"),
        ("Reparador Capilar 60ml", "Tampa Transparente", 1, "un"),
        ("Reparador Capilar 60ml", "Rótulo Reparador", 1, "un"),
        ("Reparador Capilar 60ml", "Essência Base", 0.06, "L"),
    ]

    for produto_final, insumo_nome, qtd_por_unidade, unidade in formula_exemplo:
        existe = cur.execute(
            "SELECT 1 FROM formulas WHERE produto_final=? AND insumo_nome=?",
            (produto_final, insumo_nome),
        ).fetchone()
        if not existe:
            cur.execute(
                """
                INSERT INTO formulas (produto_final, insumo_nome, qtd_por_unidade, unidade, criado_em)
                VALUES (?, ?, ?, ?, ?)
                """,
                (produto_final, insumo_nome, qtd_por_unidade, unidade, now()),
            )

    conn.commit()
    conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def gerar_numero_op():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) AS total FROM ops").fetchone()["total"]
    conn.close()
    return f"OP-{datetime.now().strftime('%Y%m%d')}-{total + 1:04d}"


BASE_HTML = """
<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sistema OP Produção</title>
  <style>
    body { font-family: Arial, sans-serif; background:#f5f6f8; margin:0; padding:0; }
    .topo { background:#111827; color:white; padding:18px 24px; }
    .topo h1 { margin:0; font-size:24px; }
    .menu { background:white; padding:12px 24px; border-bottom:1px solid #ddd; }
    .menu a { margin-right:14px; text-decoration:none; color:#1f2937; font-weight:bold; }
    .container { padding:24px; }
    .card { background:white; padding:18px; border-radius:12px; box-shadow:0 2px 10px rgba(0,0,0,0.08); margin-bottom:18px; }
    input, select, textarea { width:100%; padding:10px; margin-top:6px; margin-bottom:12px; border:1px solid #ccc; border-radius:8px; }
    button { background:#111827; color:white; border:none; padding:10px 16px; border-radius:8px; cursor:pointer; }
    table { width:100%; border-collapse:collapse; background:white; }
    th, td { padding:10px; border-bottom:1px solid #e5e7eb; text-align:left; }
    th { background:#f3f4f6; }
    .ok { color:green; font-weight:bold; }
    .pendente { color:#b45309; font-weight:bold; }
    .alerta { background:#fef3c7; color:#92400e; padding:10px; border-radius:8px; margin-bottom:14px; }
    .flash { background:#dcfce7; color:#166534; padding:10px; border-radius:8px; margin-bottom:14px; }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:18px; }
    @media (max-width: 800px) { .grid { grid-template-columns:1fr; } }
  </style>
</head>
<body>
  <div class="topo">
    <h1>Sistema de OP de Produção</h1>
  </div>
  <div class="menu">
    <a href="{{ url_for('home') }}">Início</a>
    <a href="{{ url_for('estoque') }}">Estoque</a>
    <a href="{{ url_for('formulas') }}">Fórmulas</a>
    <a href="{{ url_for('nova_op') }}">Nova OP</a>
    <a href="{{ url_for('listar_ops') }}">Ordens de Produção</a>
  </div>
  <div class="container">
    {% with messages = get_flashed_messages() %}
      {% if messages %}
        {% for message in messages %}
          <div class="flash">{{ message }}</div>
        {% endfor %}
      {% endif %}
    {% endwith %}
    {{ content|safe }}
  </div>
</body>
</html>
"""


@app.route("/")
def home():
    conn = get_conn()
    total_ops = conn.execute("SELECT COUNT(*) AS total FROM ops").fetchone()["total"]
    total_formulas = conn.execute("SELECT COUNT(DISTINCT produto_final) AS total FROM formulas").fetchone()["total"]
    itens_estoque = conn.execute("SELECT COUNT(*) AS total FROM estoque").fetchone()["total"]
    ultimas_ops = conn.execute(
        "SELECT * FROM ops ORDER BY id DESC LIMIT 5"
    ).fetchall()
    conn.close()

    content = f"""
    <div class='grid'>
      <div class='card'><h3>Total de OPs</h3><p style='font-size:28px'>{total_ops}</p></div>
      <div class='card'><h3>Produtos com fórmula</h3><p style='font-size:28px'>{total_formulas}</p></div>
      <div class='card'><h3>Itens no estoque</h3><p style='font-size:28px'>{itens_estoque}</p></div>
      <div class='card'><h3>Status</h3><p>Sistema pronto para gerar OP automática.</p></div>
    </div>
    <div class='card'>
      <h3>Últimas OPs</h3>
      <table>
        <tr><th>Número</th><th>Produto</th><th>Quantidade</th><th>Status</th><th>Ação</th></tr>
        {''.join([f"<tr><td>{op['numero_op']}</td><td>{op['produto_final']}</td><td>{op['quantidade_planejada']}</td><td>{op['status']}</td><td><a href='/op/{op['id']}'>Abrir</a></td></tr>" for op in ultimas_ops]) or '<tr><td colspan=5>Nenhuma OP criada ainda.</td></tr>'}
      </table>
    </div>
    """
    return render_template_string(BASE_HTML, content=content)


@app.route("/estoque", methods=["GET", "POST"])
def estoque():
    conn = get_conn()
    if request.method == "POST":
        item_nome = request.form["item_nome"].strip()
        quantidade = float(request.form["quantidade"])
        unidade = request.form["unidade"].strip()

        existente = conn.execute(
            "SELECT * FROM estoque WHERE item_nome=?", (item_nome,)
        ).fetchone()

        if existente:
            conn.execute(
                "UPDATE estoque SET quantidade=?, unidade=?, atualizado_em=? WHERE item_nome=?",
                (quantidade, unidade, now(), item_nome),
            )
        else:
            conn.execute(
                "INSERT INTO estoque (item_nome, quantidade, unidade, atualizado_em) VALUES (?, ?, ?, ?)",
                (item_nome, quantidade, unidade, now()),
            )
        conn.commit()
        flash("Estoque atualizado com sucesso.")
        conn.close()
        return redirect(url_for("estoque"))

    itens = conn.execute("SELECT * FROM estoque ORDER BY item_nome").fetchall()
    conn.close()

    content = f"""
    <div class='grid'>
      <div class='card'>
        <h3>Cadastrar ou atualizar estoque</h3>
        <form method='post'>
          <label>Nome do item</label>
          <input name='item_nome' required>
          <label>Quantidade</label>
          <input name='quantidade' type='number' step='0.001' required>
          <label>Unidade</label>
          <input name='unidade' value='un' required>
          <button type='submit'>Salvar</button>
        </form>
      </div>
      <div class='card'>
        <h3>Exemplo de uso</h3>
        <p>Cadastre itens como frasco, tampa, válvula, rótulo e matéria-prima.</p>
        <p>Depois, o sistema usa isso para gerar a OP automática.</p>
      </div>
    </div>

    <div class='card'>
      <h3>Estoque atual</h3>
      <table>
        <tr><th>Item</th><th>Quantidade</th><th>Unidade</th><th>Atualizado em</th></tr>
        {''.join([f"<tr><td>{i['item_nome']}</td><td>{i['quantidade']}</td><td>{i['unidade']}</td><td>{i['atualizado_em']}</td></tr>" for i in itens])}
      </table>
    </div>
    """
    return render_template_string(BASE_HTML, content=content)


@app.route("/formulas", methods=["GET", "POST"])
def formulas():
    conn = get_conn()
    if request.method == "POST":
        produto_final = request.form["produto_final"].strip()
        insumo_nome = request.form["insumo_nome"].strip()
        qtd_por_unidade = float(request.form["qtd_por_unidade"])
        unidade = request.form["unidade"].strip()

        conn.execute(
            "INSERT INTO formulas (produto_final, insumo_nome, qtd_por_unidade, unidade, criado_em) VALUES (?, ?, ?, ?, ?)",
            (produto_final, insumo_nome, qtd_por_unidade, unidade, now()),
        )
        conn.commit()
        flash("Item da fórmula cadastrado com sucesso.")
        conn.close()
        return redirect(url_for("formulas"))

    itens = conn.execute(
        "SELECT * FROM formulas ORDER BY produto_final, insumo_nome"
    ).fetchall()
    produtos = conn.execute(
        "SELECT DISTINCT produto_final FROM formulas ORDER BY produto_final"
    ).fetchall()
    conn.close()

    blocos = []
    for p in produtos:
        nome_produto = p["produto_final"]
        itens_prod = [i for i in itens if i["produto_final"] == nome_produto]
        linhas = "".join([
            f"<tr><td>{x['insumo_nome']}</td><td>{x['qtd_por_unidade']}</td><td>{x['unidade']}</td></tr>"
            for x in itens_prod
        ])
        blocos.append(
            f"<div class='card'><h3>{nome_produto}</h3><table><tr><th>Insumo</th><th>Qtd por unidade</th><th>Unidade</th></tr>{linhas}</table></div>"
        )

    content = f"""
    <div class='grid'>
      <div class='card'>
        <h3>Cadastrar fórmula técnica</h3>
        <form method='post'>
          <label>Produto final</label>
          <input name='produto_final' placeholder='Ex: Reparador Capilar 60ml' required>
          <label>Insumo</label>
          <input name='insumo_nome' placeholder='Ex: Frasco Reparador 60ml' required>
          <label>Qtd por unidade produzida</label>
          <input name='qtd_por_unidade' type='number' step='0.001' required>
          <label>Unidade</label>
          <input name='unidade' value='un' required>
          <button type='submit'>Adicionar à fórmula</button>
        </form>
      </div>
      <div class='card'>
        <h3>Como funciona</h3>
        <p>Se 1 reparador usa 1 frasco + 1 válvula + 1 tampa, então para 10.000 unidades o sistema calcula tudo sozinho.</p>
      </div>
    </div>
    {''.join(blocos) or "<div class='card'>Nenhuma fórmula cadastrada ainda.</div>"}
    """
    return render_template_string(BASE_HTML, content=content)


@app.route("/op/nova", methods=["GET", "POST"])
def nova_op():
    conn = get_conn()
    produtos = conn.execute(
        "SELECT DISTINCT produto_final FROM formulas ORDER BY produto_final"
    ).fetchall()

    if request.method == "POST":
        produto_final = request.form["produto_final"]
        quantidade_planejada = float(request.form["quantidade_planejada"])
        observacao = request.form.get("observacao", "").strip()
        numero_op = gerar_numero_op()

        formula = conn.execute(
            "SELECT * FROM formulas WHERE produto_final=?",
            (produto_final,),
        ).fetchall()

        if not formula:
            flash("Esse produto não possui fórmula cadastrada.")
            conn.close()
            return redirect(url_for("nova_op"))

        cur = conn.cursor()
        cur.execute(
            "INSERT INTO ops (numero_op, produto_final, quantidade_planejada, status, observacao, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
            (numero_op, produto_final, quantidade_planejada, "Aberta", observacao, now()),
        )
        op_id = cur.lastrowid

        for item in formula:
            quantidade_necessaria = item["qtd_por_unidade"] * quantidade_planejada
            cur.execute(
                "INSERT INTO op_itens (op_id, item_nome, quantidade_necessaria, unidade, separado) VALUES (?, ?, ?, ?, 0)",
                (op_id, item["insumo_nome"], quantidade_necessaria, item["unidade"]),
            )

        conn.commit()
        flash(f"OP {numero_op} gerada com sucesso.")
        conn.close()
        return redirect(url_for("detalhe_op", op_id=op_id))

    conn.close()

    options = "".join([f"<option value='{p['produto_final']}'>{p['produto_final']}</option>" for p in produtos])
    content = f"""
    <div class='card'>
      <h3>Gerar nova OP automática</h3>
      <form method='post'>
        <label>Produto final</label>
        <select name='produto_final' required>{options}</select>
        <label>Quantidade planejada</label>
        <input name='quantidade_planejada' type='number' step='0.001' placeholder='Ex: 10000' required>
        <label>Observação</label>
        <textarea name='observacao' placeholder='Ex: Separar frascos, válvulas e tampas para produção do dia'></textarea>
        <button type='submit'>Gerar OP</button>
      </form>
    </div>
    """
    return render_template_string(BASE_HTML, content=content)


@app.route("/ops")
def listar_ops():
    conn = get_conn()
    ops = conn.execute("SELECT * FROM ops ORDER BY id DESC").fetchall()
    conn.close()

    content = f"""
    <div class='card'>
      <h3>Ordens de Produção</h3>
      <table>
        <tr><th>Número</th><th>Produto</th><th>Quantidade</th><th>Status</th><th>Criado em</th><th>Ação</th></tr>
        {''.join([f"<tr><td>{op['numero_op']}</td><td>{op['produto_final']}</td><td>{op['quantidade_planejada']}</td><td>{op['status']}</td><td>{op['criado_em']}</td><td><a href='/op/{op['id']}'>Ver</a></td></tr>" for op in ops]) or '<tr><td colspan=6>Nenhuma OP cadastrada.</td></tr>'}
      </table>
    </div>
    """
    return render_template_string(BASE_HTML, content=content)


@app.route("/op/<int:op_id>")
def detalhe_op(op_id):
    conn = get_conn()
    op = conn.execute("SELECT * FROM ops WHERE id=?", (op_id,)).fetchone()
    itens = conn.execute(
        "SELECT * FROM op_itens WHERE op_id=? ORDER BY id", (op_id,)
    ).fetchall()

    linhas = []
    for item in itens:
        estoque_item = conn.execute(
            "SELECT * FROM estoque WHERE item_nome=?", (item["item_nome"],)
        ).fetchone()
        saldo = estoque_item["quantidade"] if estoque_item else 0
        status = "OK" if saldo >= item["quantidade_necessaria"] else "FALTA"
        classe = "ok" if status == "OK" else "pendente"
        linhas.append(
            f"<tr><td>{item['item_nome']}</td><td>{item['quantidade_necessaria']}</td><td>{item['unidade']}</td><td>{saldo}</td><td class='{classe}'>{status}</td></tr>"
        )

    conn.close()

    content = f"""
    <div class='card'>
      <h3>{op['numero_op']}</h3>
      <p><strong>Produto:</strong> {op['produto_final']}</p>
      <p><strong>Quantidade planejada:</strong> {op['quantidade_planejada']}</p>
      <p><strong>Status:</strong> {op['status']}</p>
      <p><strong>Observação:</strong> {op['observacao'] or '-'} </p>
      <p><strong>Criado em:</strong> {op['criado_em']}</p>
    </div>

    <div class='card'>
      <h3>Separação automática de material</h3>
      <table>
        <tr><th>Item</th><th>Necessário</th><th>Unidade</th><th>Saldo em estoque</th><th>Conferência</th></tr>
        {''.join(linhas)}
      </table>
    </div>
    """
    return render_template_string(BASE_HTML, content=content)
import os

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)