import os
import base64
import requests
from flask import Flask, render_template, request, redirect, send_file, flash
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
from dotenv import load_dotenv

load_dotenv()

UPLOAD_FOLDER = "uploads"
SIGNED_FOLDER = "signed"

app = Flask(__name__)
app.secret_key = "segredo"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["SIGNED_FOLDER"] = SIGNED_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(SIGNED_FOLDER, exist_ok=True)

# Configuração de e-mail
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", 587))
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "True") == "True"
app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "False") == "True"
mail = Mail(app)

# Configuração D4Sign
API_KEY = os.getenv("D4SIGN_API_KEY")
CRYPTO_KEY = os.getenv("D4SIGN_CRYPTO_KEY")
BASE_URL = os.getenv("D4SIGN_BASE_URL", "https://sandbox.d4sign.com.br/api/v1")

# -------------------------------------------------------------------
# Rotas
# -------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    file = request.files.get("file")

    if not file or not file.filename.endswith(".pdf"):
        flash("Erro: Apenas arquivos PDF são permitidos.")
        return redirect("/")

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    try:
        # 1️⃣ Cria envelope / documento
        url_create = f"{BASE_URL}/documents/02d04707-015f-4124-9668-1af4cec5b6e3/upload?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"
        headers ={
            "tokenAPI": API_KEY
        }
        with open(filepath, "rb") as f:
            file = {"file": (os.path.basename(filepath), f, "application/pdf")}
            resp = requests.post(url_create, headers=headers, files=file)
        
            data = resp.json()
            return data
        if resp.status_code != 200 or not data.get("uuid"):
            flask(f"Erro ao enviar documento: {data}")
            return redirect("/")
        
        uuid_doc = data["uuid"]
        nome_doc = data.get("name", filename)

        url_signer = f"{BASE_URL}/documents/{uuid_doc}/signers?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"
        payload = {"email": email, "act": "1"}
        resp_signer = requests.post(url_signer, json=payload)
        data_signer = resp_signer.json()

        if resp_signer.status_code != 200 or data_signer.get("status") != "Sucesso!!":
            flash(f"Erro ao cadastrar signatário: {data_signer}")
            return redirect("/")
        
        flash(f"Documento '{nome_doc}' enviado para {email} com sucesso!")

        return redirect("/documentos")

        
    except Exception as e:
        flash(f"Erro inesperado: {e}")
        print(e)
        return redirect("/")

@app.route("/documentos")
def listar_documentos():
    url = f"{BASE_URL}/documents?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"
    headers = {
        "accept": "application/json"
        }
    resp = requests.get(url, headers=headers)
    print(resp.text)
    if resp.status_code != 200:
        return f"Erro ao listar documentos: {resp.text}"
    
    try:
        documentos = resp.json()
        return documentos
    except Exception:
        return f"Erro ao interpretar resposta: {resp.text}"

@app.route("/cadastrar_signatario", methods=["POST"])
def cadastrar_signatario():
    uuid_doc = request.form.get("uuid_doc")
    email_signatario = request.form.get("email_signatario")
    act = request.form.get("act") 
    foreign = request.form.get("foreign")
    certificado_icp = request.form.get("certificadoicpbr")

    if not uuid_doc or not email_signatario:
        return {"Error": "Documento ou email do signatário não foi informado."}, 400
    
    url = f"{BASE_URL}/documents/{uuid_doc}/createlist?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"

    payload = {
        "signers":[
            {
                "email": email_signatario,
                "act": act,
                "foreign": foreign,
                "certificadoicpbr": certificado_icp,

        }
        ]
    }

    headers = {
        "accept": "application/json",
        "content-type": "application/json"
    }
    

    resp = requests.post(url, json=payload, headers=headers)

    try:
        data = resp.json()
        print(data)
    except Exception:
        return {"error": f"Erro ao interpretar resposta da API", 
                "raw": resp.text}, 500

    if resp.status_code == 200:
        return {
            "message": f"✅ Signatário {email_signatario} cadastrado no documento {uuid_doc} com sucesso!", 
            "response": data
        }, 200
    else:
        return {
            "Erro": "Erro ao cadastrar signatário", 
            "status_code": resp.status_code,
            "response": data
            }, resp.status_code

@app.route("/enviar", methods=["POST"])
def enviar_para_signatario():
    uuid_doc = request.form.get("uuid_doc")
    email_signatario = request.form.get("email_signatario")
    mensagem = request.form.get("mensagem", "Segue documento para contrato do serviço.")

    if not uuid_doc or not email_signatario:
        flash("Documento  ou email do Signatário não Foi informado.")
        return redirect("/")
    
    url = f"{BASE_URL}/documents/{uuid_doc}/sendtosigner?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"
    
    payload = {
        "signers": [
            {
                "email": email_signatario,
                "act": "1"
            }
        ],
        "message": mensagem,
    }

    headers = {
        "accept": "application/json",
        "content-type": "application/json"
    }

    resp = requests.post(url, json=payload, headers=headers)
    print(resp.text[:300])

    try:
        data = resp.json()
    except Exception:
        flash(f"Erro ao interpretar resposta: {resp.text}")
        return redirect("/")
    
    if resp.status_code !=  200 and data.get("status") == "Sucesso!!":
        flash(f"Documento {uuid_doc} enviado para o signatario {email_signatario} com sucesso!")
    else:
        flash(f"Erro ao enviar documento: {data}")

    return redirect("/documentos")

@app.route("/status/<uuid_doc>/<email>")
def status(uuid_doc, email):
    url = f"{BASE_URL}/documents/{uuid_doc}?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"
    headers = {
        "accept": "application/json",
        }

    resp = requests.get(url, headers=headers)
    print(resp.text)

    if resp.status_code != 200:
        return {
            "erro": "Erro ao consultar status do documento",
            "status_code": resp.status_code,
            "detalhe": resp.text
        }, resp.status_code


    status_data = resp.json()

    if not isinstance(status_data, list) or len(status_data) == 0:
        return {
            "Erro:" "resposta inesperada da API"
            "response": status_data
        }, 500
    
    documento = status_data[0]
    status_doc = documento.get("statusName")

    if not status_doc:
        return {
            "erro": "status do documento não encontrado na resposta da API",
            "response": status_data
        }, 404

    if status_doc.lower() in ["Finalizado", "finished"]:
        return f"""
            Documento já foi assinado!<br>
            <a href="/documentos/{uuid_doc}/download/{email}">Clique aqui para baixar o documento assinado.</a><br>
        """
    else:
        return f""" <br>
        Status atual: {status_doc} <br>
        """


@app.route("/documentos/<uuid_doc>/download/<email>")
def download_signed(uuid_doc, email):
    url = f"{BASE_URL}/documents/{uuid_doc}/download?tokenAPI={API_KEY}&cryptKey={CRYPTO_KEY}"

    payload= {
        "type": "pdf",
        "language" : "pt_BR",
        "encoding": False,
        "document": False
    }

    headers = {
        "accept": "application/json",
        "content-type": "application/json"
    }

    resp = requests.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        return f"Erro ao baixar documento: {resp.text}"

    try:
        data = resp.json()
    except Exception:
        return f"Erroooo ao interpretar resposta: {resp.text}"
    
    if "url" in data:
        return redirect(data["url"])
    
    file_content = base64.b64decode(data.get("arquivo", ""))

    filepath = os.path.join(app.config["SIGNED_FOLDER"], f"{uuid_doc}.pdf")
    with open(filepath, "wb") as f:
        f.write(file_content)

    # Envia por e-mail
    msg = Message(
        subject="Seu documento assinado",
        sender=app.config["MAIL_USERNAME"],
        recipients=[email],
        body="Segue em anexo o documento assinado com sucesso."
    )
    with open(filepath, "rb") as fp:
        msg.attach(f"{uuid_doc}.pdf", "application/pdf", fp.read())
    mail.send(msg)

    return send_file(filepath, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)
