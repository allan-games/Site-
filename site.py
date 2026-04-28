from flask import Flask, request, render_template_string, redirect, url_for
from datetime import datetime, timedelta
import json
import os
import threading
import signal
import sys

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ARQUIVO = os.path.join(BASE_DIR, "pedidos.json")
BANIDOS_ARQ = os.path.join(BASE_DIR, "banidos.json")

ultimo_pedido = {}
tentativas = {}

TEMPO_BLOQUEIO = 180

# =========================
# GARANTE ARQUIVOS
# =========================
def garantir_arquivo(caminho, padrao):
    if not os.path.exists(caminho):
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(padrao, f, indent=4, ensure_ascii=False)

garantir_arquivo(ARQUIVO, [])
garantir_arquivo(BANIDOS_ARQ, [])

# =========================
# FUNÇÕES
# =========================
def carregar_banidos():
    try:
        with open(BANIDOS_ARQ, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def salvar_banidos(lista):
    with open(BANIDOS_ARQ, "w", encoding="utf-8") as f:
        json.dump(lista, f, indent=4, ensure_ascii=False)

def carregar_pedidos():
    try:
        with open(ARQUIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def salvar_pedidos(lista):
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(lista, f, indent=4, ensure_ascii=False)

# =========================
# TERMINAL
# =========================
def comandos():
    global ultimo_pedido, tentativas

    while True:
        try:
            cmd = input("> ")

            if cmd.startswith("/ban"):
                partes = cmd.split(" ")
                if len(partes) < 2:
                    print("Uso: /ban ID")
                    continue

                user = partes[1]
                b = carregar_banidos()

                if user not in b:
                    b.append(user)
                    salvar_banidos(b)
                    ultimo_pedido.pop(user, None)
                    tentativas.pop(user, None)
                    print("🚫 BANIDO:", user)

            elif cmd.startswith("/unban"):
                partes = cmd.split(" ")
                if len(partes) < 2:
                    print("Uso: /unban ID")
                    continue

                user = partes[1]
                b = carregar_banidos()

                if user in b:
                    b.remove(user)
                    salvar_banidos(b)
                    print("✅ DESBANIDO:", user)

            elif cmd == "/reset":
                ultimo_pedido = {}
                tentativas = {}
                print("⏱️ Tempos zerados")

            elif cmd == "/restart":
                print("🔄 Reiniciando...")
                os.execv(sys.executable, [sys.executable] + sys.argv)

            elif cmd == "/off":
                print("🛑 Desligando...")
                os.kill(os.getpid(), signal.SIGTERM)

            elif cmd == "/verban":
                print("🚫 Banidos:", carregar_banidos())

            else:
                print("❓ Comando inválido")

        except Exception as e:
            print("Erro:", e)

threading.Thread(target=comandos, daemon=True).start()

# =========================
# HTML
# =========================
HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Peça sua Música</title>
</head>

<body style="text-align:center;font-family:Arial;background:#1e1e2f;color:white;">

<h1>🎶 Peça sua Música</h1>

<form action="/enviar" method="post">
<input name="nome" placeholder="Seu nome" required><br><br>
<input name="musica" placeholder="Música" required><br><br>
<input type="hidden" name="user_id" id="user_id">
<button>Enviar</button>
</form>

<div id="timer"></div>
<div id="msg"></div>

<script>
let userId = localStorage.getItem("user_id");

if (!userId) {
    userId = Math.random().toString(36).substring(2);
    localStorage.setItem("user_id", userId);
}

document.getElementById("user_id").value = userId;

let tempo = {{tempo}};
let el = document.getElementById("timer");

function formatar(s){
    let h=Math.floor(s/3600);
    let m=Math.floor((s%3600)/60);
    let sec=s%60;
    return String(h).padStart(2,'0')+":"+
           String(m).padStart(2,'0')+":"+
           String(sec).padStart(2,'0');
}

function timer(t){
    function loop(){
        if(t<=0){
            el.innerHTML="✅ Pode enviar!";
            return;
        }
        el.innerHTML="⏳ Próxima música em: "+formatar(t);
        t--;
        setTimeout(loop,1000);
    }
    loop();
}

if(tempo>0){
    timer(tempo);
}else{
    el.innerHTML="✅ Pode enviar!";
}

{% if msg %}
document.getElementById("msg").innerHTML="{{msg}}";
{% endif %}
</script>

</body>
</html>
"""

# =========================
# ROTAS
# =========================
@app.route("/")
def home():
    user = request.args.get("user_id")

    banidos = carregar_banidos()

    if user in banidos:
        return render_template_string(HTML, tempo=0, msg="🚫 Banido")

    tempo_restante = 0

    if user in ultimo_pedido:
        diff = datetime.now() - ultimo_pedido[user]

        if diff < timedelta(seconds=TEMPO_BLOQUEIO):
            tempo_restante = TEMPO_BLOQUEIO - int(diff.total_seconds())

    return render_template_string(HTML, tempo=tempo_restante, msg=request.args.get("msg"))

@app.route("/enviar", methods=["POST"])
def enviar():
    user = request.form.get("user_id")
    nome = request.form.get("nome")
    musica = request.form.get("musica")
    agora = datetime.now()

    banidos = carregar_banidos()

    if user in banidos:
        ultimo_pedido.pop(user, None)
        tentativas.pop(user, None)
        return redirect(url_for("home", user_id=user, msg="🚫 Banido"))

    if user in ultimo_pedido:
        diff = agora - ultimo_pedido[user]

        if diff < timedelta(seconds=TEMPO_BLOQUEIO):
            tentativas[user] = tentativas.get(user, 0) + 1

            if tentativas[user] > 3:
                ultimo_pedido[user] += timedelta(minutes=7)

            if tentativas[user] > 5:
                ultimo_pedido[user] += timedelta(minutes=10)

            if tentativas[user] > 7:
                banidos.append(user)
                salvar_banidos(banidos)

                ultimo_pedido.pop(user, None)
                tentativas.pop(user, None)

                return redirect(url_for("home", user_id=user, msg="🚫 Banido por spam"))

            return redirect(url_for("home", user_id=user, msg="⏳ Aguarde"))

    tentativas[user] = 0
    ultimo_pedido[user] = agora

    dados = carregar_pedidos()
    dados.append({
        "nome": nome,
        "musica": musica,
        "hora": agora.strftime("%H:%M:%S"),
        "user": user
    })

    salvar_pedidos(dados)

    print("🎧 Pedido:", nome, "-", musica)

    return redirect(url_for("home", user_id=user, msg="✅ Enviado"))

# =========================
# RUN
# =========================
if __name__ == "__main__":
    print("🔥 Sistema iniciado")
    print("Comandos:")
    print("/ban ID | /unban ID | /reset | /restart | /off | /verban")

    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)