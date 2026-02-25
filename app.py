from flask import Flask, render_template, request, redirect, url_for, flash, Response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import csv
import re

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///clientes.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

class Cliente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    whatsapp = db.Column(db.String(40), nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

def normalizar_whatsapp(texto):
    # mantém só dígitos
    return re.sub(r"\D", "", texto or "")

def email_parece_valido(email):
    email = (email or "").strip()
    if email == "":
        return True  # email é opcional
    # validação simples (leve): tem @ e ponto depois
    return ("@" in email) and ("." in email.split("@")[-1])

def whatsapp_parece_valido(whats_digits):
    if whats_digits == "":
        return True  # whatsapp é opcional
    # Brasil: normalmente 10 ou 11 dígitos (DDD + número)
    return len(whats_digits) in (10, 11, 12, 13)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/clientes")
def clientes():
    q = (request.args.get("q") or "").strip()
    ordem = (request.args.get("ordem") or "recentes").strip()

    query = Cliente.query

    if q:
        like = f"%{q}%"
        query = query.filter(
            (Cliente.nome.ilike(like)) |
            (Cliente.email.ilike(like)) |
            (Cliente.whatsapp.ilike(like))
        )

    if ordem == "nome":
        query = query.order_by(Cliente.nome.asc())
    else:
        query = query.order_by(Cliente.id.desc())  # recentes

    lista = query.all()
    return render_template("clientes.html", clientes=lista, q=q, ordem=ordem)

@app.route("/clientes/novo", methods=["GET", "POST"])
def novo_cliente():
    if request.method == "POST":
        nome = (request.form.get("nome") or "").strip()
        email = (request.form.get("email") or "").strip()
        whatsapp_raw = (request.form.get("whatsapp") or "").strip()

        whatsapp = normalizar_whatsapp(whatsapp_raw)

        if not nome:
            flash("O nome é obrigatório.", "warning")
            return render_template("novo_cliente.html", nome=nome, email=email, whatsapp=whatsapp_raw)

        if not email_parece_valido(email):
            flash("Email parece inválido. Ex: nome@dominio.com", "warning")
            return render_template("novo_cliente.html", nome=nome, email=email, whatsapp=whatsapp_raw)

        if not whatsapp_parece_valido(whatsapp):
            flash("WhatsApp inválido. Use DDD + número (ex: 11999999999).", "warning")
            return render_template("novo_cliente.html", nome=nome, email=email, whatsapp=whatsapp_raw)

        db.session.add(Cliente(nome=nome, email=email, whatsapp=whatsapp))
        db.session.commit()
        flash("Cliente cadastrado!", "success")
        return redirect(url_for("clientes"))

    return render_template("novo_cliente.html", nome="", email="", whatsapp="")

@app.route("/clientes/<int:id>/editar", methods=["GET", "POST"])
def editar_cliente(id):
    c = Cliente.query.get_or_404(id)

    if request.method == "POST":
        nome = (request.form.get("nome") or "").strip()
        email = (request.form.get("email") or "").strip()
        whatsapp_raw = (request.form.get("whatsapp") or "").strip()

        whatsapp = normalizar_whatsapp(whatsapp_raw)

        if not nome:
            flash("O nome é obrigatório.", "warning")
            return render_template("editar_cliente.html", cliente=c)

        if not email_parece_valido(email):
            flash("Email parece inválido. Ex: nome@dominio.com", "warning")
            return render_template("editar_cliente.html", cliente=c)

        if not whatsapp_parece_valido(whatsapp):
            flash("WhatsApp inválido. Use DDD + número (ex: 11999999999).", "warning")
            return render_template("editar_cliente.html", cliente=c)

        c.nome = nome
        c.email = email
        c.whatsapp = whatsapp
        db.session.commit()
        flash("Cliente atualizado!", "success")
        return redirect(url_for("clientes"))

    return render_template("editar_cliente.html", cliente=c)

@app.route("/clientes/<int:id>/apagar", methods=["POST"])
def apagar_cliente(id):
    c = Cliente.query.get_or_404(id)
    db.session.delete(c)
    db.session.commit()
    flash("Cliente removido.", "success")
    return redirect(url_for("clientes"))

@app.route("/clientes/exportar.csv")
def exportar_csv():
    # exporta a lista completa (respeita busca/ordem também)
    q = (request.args.get("q") or "").strip()
    ordem = (request.args.get("ordem") or "recentes").strip()

    query = Cliente.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Cliente.nome.ilike(like)) |
            (Cliente.email.ilike(like)) |
            (Cliente.whatsapp.ilike(like))
        )

    if ordem == "nome":
        query = query.order_by(Cliente.nome.asc())
    else:
        query = query.order_by(Cliente.id.desc())

    clientes = query.all()

    def gerar():
        output = []
        writer = csv.writer(output)

        # Cabeçalho
        writer.writerow(["id", "nome", "email", "whatsapp", "criado_em"])
        yield "".join(output)
        output.clear()

        for c in clientes:
            writer.writerow([
                c.id,
                c.nome,
                c.email or "",
                c.whatsapp or "",
                c.criado_em.strftime("%Y-%m-%d %H:%M:%S") if c.criado_em else ""
            ])
            yield "".join(output)
            output.clear()

    headers = {
        "Content-Disposition": "attachment; filename=clientes.csv",
        "Content-Type": "text/csv; charset=utf-8",
    }
    return Response(gerar(), headers=headers)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
