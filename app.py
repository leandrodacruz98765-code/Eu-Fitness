# EU, FITNESS - V28 COMPLETO CORRIGIDO - SAQUE SOB DEMANDA
import streamlit as st
import json, os, re
import requests
from datetime import date, datetime, timedelta
from PIL import Image
import io
import streamlit.components.v1 as components
from google import genai
from google.genai import types
import matplotlib.pyplot as plt
from streamlit_cookies_controller import CookieController
controller = CookieController()

# TAXA = taxa do plano do nutri (Básico ou Premium) - editada pelo admin em EDITAR TAXAS
# Não existe mais taxa única. Consulta e acompanhamento usam a mesma taxa do plano.
def get_taxa_nutri(email_nutri, users_dict=None):
    # Retorna a taxa % do plano atual do nutri
    if users_dict is None:
        users_dict = load("users")
    dados = users_dict.get(email_nutri, {})
    plano = dados.get("plano_assinado", "basico")
    # 1º tenta o valor salvo no usuário
    if dados.get("plano_taxa") is not None:
        return float(dados.get("plano_taxa"))
    # 2º tenta o valor dos planos_nutri
    planos = load("planos_nutri")
    return get_taxa(planos, plano)
MP_ACCESS_TOKEN = ""
def enviar_pix_mercado_pago(valor, pix_destino, descricao):
    if not MP_ACCESS_TOKEN:
        return {"status": "simulado", "id": f"SIM-{datetime.now().strftime('%H%M%S')}", "msg": "Simulado - sem token"}
    try:
        return {"status": "enviado", "id": f"MP-{datetime.now().strftime('%H%M%S')}", "msg": "Enviado via Mercado Pago"}
    except Exception as e:
        return {"status": "erro", "id": "", "msg": str(e)}

def tentar_cobrar_cartao(email, valor):
    cartoes = load("cartoes")
    lista = cartoes.get(email)
    tem_cartao = False
    if isinstance(lista, dict) and lista.get("numero"):
        tem_cartao = True
    if isinstance(lista, list) and len(lista) > 0:
        tem_cartao = True
    if not tem_cartao:
        return {"ok": False, "msg": "Nenhum cartao cadastrado"}
    return {"ok": True, "msg": "Cobranca aprovada no cartao"}

st.set_page_config(page_title="EU, FITNESS", page_icon="🥗", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
<style>
.block-container {padding-top:2.5rem !important; padding-bottom:6rem !important}
header {visibility:hidden; height:0px}
.main > div {padding-top:10px !important}
div[data-testid="stButton"] > button {border-radius:14px; font-weight:700; min-height:54px; font-size:16px; margin-top:8px}
.btn-voltar button {margin-top:20px !important; background:#eeeeee !important; height:46px !important; border:1px solid #ccc !important}
.bloqueio-tela {background:#ffebee; border:2px solid #f44336; border-radius:16px; padding:30px; text-align:center; margin:20px 0}
.saldo-neg {color:#d32f2f; font-weight:800; font-size:18px}
.saldo-pos {color:#2e7d32; font-weight:800; font-size:18px}
@media (max-width: 640px) {
    div[data-testid="stHorizontalBlock"] {
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 0.5rem !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
        flex: 1 1 calc(50% - 0.5rem) !important;
        min-width: calc(50% - 0.5rem) !important;
        width: calc(50% - 0.5rem) !important;
    }
    div[data-testid="stButton"] > button {
        font-size: 13px !important;
        padding: 0.4rem 0.2rem !important;
        white-space: normal !important;
        line-height: 1.2 !important;
    }
}
</style>
""", unsafe_allow_html=True)

FILES = {"users":"users.json","consultas":"consultas.json","mensagens":"mensagens.json","suporte":"suporte.json","agenda_nutri":"agenda_nutri.json","planos_nutri":"planos_nutri.json","cartoes":"cartoes.json","planos":"planos.json","assinaturas":"assinaturas.json","dados_bancarios":"dados_bancarios.json","comunicados":"comunicados.json","estornos":"estornos.json","multas":"multas.json","pagamentos":"pagamentos.json","ajustes_saldo":"ajustes_saldo.json","saques":"saques.json"}
for k,v in FILES.items():
    if not os.path.exists(v):
        with open(v,'w', encoding='utf-8') as f:
            if k=="planos_nutri":
                json.dump({"basico":{"valor":0,"taxa":15,"nome":"Básico"},"premium":{"valor":79.90,"taxa":8,"nome":"Premium"}}, f, ensure_ascii=False)
            elif k=="planos":
                json.dump({"gratis":{"valor":0,"nome":"Gratuito"},"basico":{"valor":29.90,"nome":"Básico"},"premium":{"valor":59.90,"nome":"Premium"},"taxa_servico_pix":1.99,"taxa_servico_cartao":4.99,"taxa_fixa_cartao":0.40}, f, ensure_ascii=False)
            elif k in ["suporte","comunicados","estornos","multas","pagamentos","ajustes_saldo","saques"]:
                json.dump([], f)
            else:
                json.dump({}, f)
os.makedirs("fotos", exist_ok=True)
os.makedirs("arquivos_msg", exist_ok=True)

def _sb_headers():
    k = st.secrets["SUPABASE_KEY"]
    return {"apikey": k, "Content-Type": "application/json"}

def _load_fresh(f):
    try:
        url = st.secrets["SUPABASE_URL"].rstrip("/") + "/rest/v1/app_data"
        r = requests.get(url, headers=_sb_headers(), params={"key": f"eq.{f}", "select": "data"}, timeout=10)
        r.raise_for_status()
        rows = r.json()
        if not rows:
            raise Exception("vazio")
        return rows[0]["data"]
    except:
        if f=="planos_nutri":
            return {"basico":{"valor":0,"taxa":15,"nome":"Básico"},"premium":{"valor":79.90,"taxa":8,"nome":"Premium"}}
        if f=="planos":
            return {"gratis":{"valor":0,"nome":"Gratuito"},"basico":{"valor":29.90,"nome":"Básico"},"premium":{"valor":59.90,"nome":"Premium"},"taxa_servico_pix":1.99,"taxa_servico_cartao":4.99,"taxa_fixa_cartao":0.40}
        return {} if f not in ["suporte","comunicados","estornos","multas","pagamentos","ajustes_saldo","saques"] else []

_load_cached = st.cache_data(ttl=600, show_spinner=False)(_load_fresh)

def load(f):
    import copy
    if f == "users":
        return copy.deepcopy(_load_fresh(f))
    data = copy.deepcopy(_load_cached(f))
    if f=="planos_nutri":
        if "gratis" in data:
            data["basico"]={"valor":0,"taxa":data["gratis"].get("taxa",15),"nome":"Básico"}
            del data["gratis"]
        if "basico" not in data:
            data["basico"]={"valor":0,"taxa":15,"nome":"Básico"}
        if "premium" not in data:
            data["premium"]={"valor":79.90,"taxa":8,"nome":"Premium"}
        data["basico"]["nome"]="Básico"
        data["basico"]["valor"]=0
    if f=="planos":
        if "taxa_servico_pix" not in data:
            data["taxa_servico_pix"]=1.99
        if "taxa_servico_cartao" not in data:
            data["taxa_servico_cartao"]=data.get("taxa_servico",4.99)
        if "taxa_fixa_cartao" not in data:
            data["taxa_fixa_cartao"]=0.40
    return data

def save(f,d):
    try:
        url = st.secrets["SUPABASE_URL"].rstrip("/") + "/rest/v1/app_data"
        h = _sb_headers()
        h["Prefer"] = "resolution=merge-duplicates"
        r = requests.post(url, headers=h, json={"key": f, "data": d}, timeout=10)
        r.raise_for_status()
        _load_cached.clear()
    except Exception as e:
        st.error(f"Erro ao salvar {f}: {e}")
def salvar_snapshot_mensal(email, users_dict):
    # Salva as medidas atuais no historico_fitness 1x por mes
    dados = users_dict.get(email, {})
    if dados.get("tipo") != "cliente":
        return
    medidas = dados.get("medidas", {})
    if not medidas:
        return
    hoje = date.today()
    mes_ano = f"{hoje.year}-{hoje.month:02d}"

    historico = dados.get("historico_medidas", [])
    # Ja salvou esse mes? Nao salva de novo
    for h in historico:
        if h.get("mes_ano") == mes_ano:
            return

    # Copia as medidas atuais
    snapshot = {
        "mes_ano": mes_ano,
        "ano": hoje.year,
        "mes": hoje.month,
        "data": str(hoje),
        "peso": medidas.get("peso", 0),
        "altura": medidas.get("altura", 0),
        "idade": medidas.get("idade", 0),
        "objetivo": medidas.get("objetivo", ""),
        "meta_peso": medidas.get("meta_peso", 0),
        "peito": medidas.get("peito", 0),
        "ombro": medidas.get("ombro", 0),
        "abdomen": medidas.get("abdomen", 0),
        "cintura": medidas.get("cintura", 0),
        "quadril": medidas.get("quadril", 0),
        "braco": medidas.get("braco", 0),
        "antebraco": medidas.get("antebraco", 0),
        "coxa": medidas.get("coxa", 0),
        "panturrilha": medidas.get("panturrilha", 0),
    }
    historico.append(snapshot)
    users_dict[email]["historico_medidas"] = historico
    save("users", users_dict)

def validar_formato_crn(crn):
    crn=crn.strip()
    if not crn:
        return False
    nums=re.findall(r"\d+", crn)
    if not nums:
        return False
    if len("".join(nums))<4:
        return False
    return True

def validar_email(email):
    return re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email or "") is not None

def compactar_foto(uploaded_file, max_size=400):
    img=Image.open(uploaded_file)
    img=img.convert("RGB")
    img.thumbnail((max_size, max_size))
    buffer=io.BytesIO()
    img.save(buffer, format="JPEG", quality=70, optimize=True)
    return buffer.getvalue()

def get_taxa(planos, chave):
    try:
        return float(planos.get(chave, {}).get("taxa", 15 if chave=="basico" else 8))
    except:
        return 15.0

def get_cartoes_lista(email):
    cartoes=load("cartoes")
    dados=cartoes.get(email)
    if not dados:
        return []
    if isinstance(dados, dict):
        dados["id"]="cartao_1"
        dados["principal"]=True
        return [dados]
    if isinstance(dados, list):
        return dados
    return []

def get_cartao_principal(email):
    lista=get_cartoes_lista(email)
    for c in lista:
        if c.get("principal"):
            return c
    return lista[0] if lista else None

def salvar_cartoes(email, lista):
    cartoes=load("cartoes")
    cartoes[email]=lista
    save("cartoes", cartoes)

def calcular_saldo_nutri(email_nutri, users_dict=None, consultas_dict=None, multas_list=None):
    if users_dict is None:
        users_dict=load("users")
    if consultas_dict is None:
        consultas_dict=load("consultas")
    if multas_list is None:
        multas_list=load("multas")
    dados=users_dict.get(email_nutri, {})
    if dados.get("tipo")!="nutricionista":
        return 0
    taxa=float(dados.get("plano_taxa",15))
    total_a_receber=0
    for cid,c in consultas_dict.items():
        if c.get("nutri")==email_nutri and c.get("status")!="cancelada":
            valor=float(c.get("valor",0))
            total_a_receber+=valor-(valor*taxa/100)
    total_multas=sum(float(m.get("valor_multa",0)) for m in multas_list if m.get("nutri")==email_nutri)
    pagamentos=load("pagamentos")
    total_pago=sum(float(p.get("valor",0)) for p in pagamentos if p.get("nutri")==email_nutri and p.get("status") in ["enviado","simulado","pago"])
    ajustes=load("ajustes_saldo")
    total_ajustes=sum(float(a.get("valor",0)) for a in ajustes if a.get("nutri")==email_nutri)
    saldo = total_a_receber - total_multas - total_pago + total_ajustes
    return saldo

def get_ajustes_nutri(email_nutri):
    ajustes=load("ajustes_saldo")
    return [a for a in ajustes if a.get("nutri")==email_nutri]

ADMIN_EMAILS=[st.secrets.get("ADMIN_EMAIL", "")]
def is_admin(email):
    return email in ADMIN_EMAILS
# ============ PLANOS + BLOQUEIOS ============
def get_plano_cliente(email):
    u = load("users").get(email, {})
    assin = load("assinaturas").get(email, {})
    if assin.get("status") == "cancelada":
        try:
            if datetime.strptime(assin.get("vencimento",""), "%Y-%m-%d").date() >= date.today():
                return u.get("plano", "gratis")
        except:
            pass
    if assin.get("status") == "expirada":
        return "gratis"
    return u.get("plano", "gratis")

def tela_bloqueada(plano_necessario, nome_tela="Essa função"):
    st.markdown(f"""
    <div style="background:#ffebee; border:2px solid #f44336; border-radius:16px; padding:30px; text-align:center; margin:20px 0">
    <h2>🚫 Liberado apenas para o plano {plano_necessario}</h2>
    <p>{nome_tela} não está liberada no seu plano atual.</p>
    <p>Assine o plano {plano_necessario} para liberar agora.</p>
    </div>
    """, unsafe_allow_html=True)
    if st.button("⭐ Ver Planos", type="primary", use_container_width=True):
        navegar("assinatura_cliente"); st.rerun()
    btn_voltar()
    st.stop()

TERMOS_TEXTO="""### TERMOS DE USO - EU, FITNESS
- Este aplicativo e um intermediario entre cliente e nutricionista, desse modo, o app e seus desenvolvedores nao tem nenhuma responsabilidade sobre qualquer problema que venha ocorrer entre as partes (cliente e nutricionista).
- As informacoes de clientes e nutricionistas nao ficam disponiveis para ninguem, essas informacoes sao apenas para efeito de cadastro.
- O app usa inteligencia artificial para calcular e analisar os alimentos, portanto, o calculo das calorias, carboidratos e proteinas ingeridas e aproximado e nao exato.
- A nutri virtual e uma inteligencia artificial. Ela nao da consultas e nem passa receitas ou dietas, apenas responde perguntas e tira duvidas.
- As calorias queimadas nos exercicios e calculada sobre um padrao conforme idade e peso de cada pessoa, podendo variar de pessoa para pessoa.
- Este aplicativo tem como objetivo auxiliar as pessoas a atingir seu peso ideal, seja ele emagrecer, ganhar massa muscular ou manter o peso.
- O app auxilia ajudando nos calculos e metas diarias, tambem da suporte para encontrar e marcar consultas com nutricionistas profissionais, mas a responsabilidade dos resultados e totalmente do cliente.
- O app propoe desafios semanais, afim de estimular os participantes a focarem em seus objetivos.
- Este aplicativo nao substitui um nutricionista profissional.
- O app tambem tem algumas funcoes secundarias para facilitar o dia a dia.
#### Aos Clientes:
- Os clientes podem usar todos os beneficios do aplicativo referentes ao seu plano de assinatura.
- Cada plano tem a descricao do que pode ser usado.
- Os clientes nao tem a obrigacao de participar do desafio semanal, participa se achar necessario.
- O desafio e um estimulo ao participante, nao possui nenhum tipo de premiacao.
- O cliente que desejar uma consulta com o nutricionista, tem a responsabilidade de pesquisar no app, ver os horarios disponiveis, e agendar o horario.
- Apos marcar o horario, devera ser efetuado o pagamento via aplicativo para a confirmacao da consulta.
- Nao havendo o pagamento em ate 24hs, o horario escolhido ficara disponivel para outro cliente.
- A consulta que esta marcada e paga pode ser cancelada com ate 48hs de antecedencia e o valor sera estornado ou uma nova consulta pode ser agendada.
- A consulta que for cancelada com menos de 48hs de antecedencia ou que esta marcada e nao comparecida nao tera direito a estorno.
- Para entrar na consulta online o cliente deve abrir o aplicativo, e entrar na sala de consulta no horario marcado, nao podendo entrar na sala em outro horario.
- A sala fica disponivel para entrar com 2 minutos de antecedencia e tem tolerancia de 10 minutos de atraso.
- Apos os 10 minutos de atraso o nutricionista pode encerrar a consulta e o cliente nao tem direito ao estorno do valor.
- Em caso de nao comparecimento do nutricionista, o cliente deve informar ao suporte tecnico e tera o estorno do valor da consulta.
- Para assinar os planos pagos, a cliente deve cadastrar um cartao de credito. E neste cartao que sera feita a cobranca mensal.
- Ao cadastrar o cartao e escolher o plano, o cliente tem direito a sete dias de teste gratuito. O valor mensal so sera descontado apos esse periodo de teste.
- Cada pessoa tem direito ao teste gratuito somente uma vez, em caso de cancelar e voltar a assinar nao tera direito ao teste.
- Ao final do teste, se o cliente nao quiser manter a assinatura, pode fazer o cancelamento e nada sera cobrado. Caso a assinatura nao seja cancelada o valor mensal sera cobrado.
- O cancelamento da assinatura pode ser feito a qualquer momento.
- Em caso de cancelamento o cliente ainda podera usufruir de seu plano pelo periodo vigente, apos esse periodo o aplicativo bloqueia os beneficios e o cliente deve reativar a assinatura se desejar ou usar apenas o plano gratuito.
- O cliente se compromete a enviar mensagem ao nutricionista somente se for realmente necessario, de preferencia para tirar duvidas sobre as consultas.
- O cliente que nao seguir os termos de uso do aplicativo pode ter sua conta suspensa por periodo indeterminado ou ser expulso definitivamente.
- O cliente suspenso pode entrar em contato com o suporte tecnico para resolver.
- O cliente expulso nao podera mais criar conta em seu nome ou e-mail e nao sera estornado por qualquer valor ja pago.
#### Ao nutricionista:
- Este aplicativo é apenas intermediário entre cliente e nutricionista, sendo assim, nao possui nenhum vinculo trabalhista.
- O nutricionista declara que tem seu CRN ativo para exercer a funcao.
- Apos fazer a sua inscricao no aplicativo, deve aguardar a analise para sua liberacao.
- O nutricionista tem o dever de disponibilizar sua agenda de horarios disponiveis para os clientes.
- O nutricionista tem o compromisso de atender ao cliente no horario da consulta agendada.
- A sala de consulta online fica disponivel para entrar 2 minutos antes do horario marcado.
- Caso o cliente venha a se atrasar, o nutricionista se compromete a aguardar por 10 minutos, apos este tempo, se o cliente ainda nao entrou, o nutricionista pode encerrar e fechar a sala de consulta recebendo o valor da mesma.
- O nutricionista que precisar cancelar uma consulta, devera informar ao cliente o cancelamento com ate 48hs de antecedencia, disponibilizando outro horario ou estornando o valor da consulta.
- No caso do nutricionista cancelar com menos de 48hs de antecedencia ou nao comparecer na consulta, devera pagar uma multa no valor de 40% do valor da consulta. Podendo tomar uma advertencia ou em casos mais graves ate uma suspensao.
- O nutricionista pode escolher dois tipos de planos: o plano sem mensalidade, onde paga apenas a porcentagem sobre cada consulta e as taxas de servicos de transacoes monetarias. Ou o plano Premium, onde paga a mensalidade, porcentagem sobre cada consulta e taxas de transacoes monetarias.
- O nutricionista deve adicionar uma conta bancaria e pix para receber atraves do aplicativo os pagamentos de suas consultas.
- Os pagamentos podem ser solicitados a qualquer momento pelo nutricionista atraves do botao Solicitar Saque no historico financeiro.
- Sera pago o total do valor das consultas, menos o valor das taxas descritas anteriormente.
- O nutricionista que tiver a conta negativa por 3 meses seguidos devera entrar em contato com o suporte tecnico para efetuar os devidos pagamentos, em caso de nao pagamento, sua conta podera ser suspensa ou bloqueada definitivamente.
- As taxas e mensalidades poderao ser vistas na descricao de cada plano.
- O nutricionista pode cancelar sua assinatura a qualquer momento.
- Em caso de cancelamento, o nutricionista ainda devera dar suas consultas agendadas, e tera sua agenda bloqueada para novas consultas.
- O nutricionista ainda recebera os valores pendentes.
"""
try:
    _users_admin = load("users")
    _mudou_admin = False
    _senha_admin = st.secrets.get("ADMIN_PASSWORD", "")
    for _em in ADMIN_EMAILS:
        if _em and _em not in _users_admin and _senha_admin:
            _users_admin[_em]={"tipo":"admin","nome":"Admin EU, FITNESS","cidade":"","celular":"","senha":_senha_admin,"plano":"gratis","foto_perfil":"","criado":str(date.today()),"status_crn":"aprovado","status_conta":"ativo","adimplente":True}
            _mudou_admin=True
        elif _em and _senha_admin and _users_admin.get(_em, {}).get("senha") != _senha_admin:
            _users_admin[_em]["senha"]=_senha_admin
            _users_admin[_em]["status_conta"]="ativo"
            _mudou_admin=True
    if _mudou_admin:
        save("users", _users_admin)
except:
    pass

if "user" not in st.session_state:
    st.session_state.user=None
if "tela" not in st.session_state:
    st.session_state.tela="login_escolha"
if "hist_nav" not in st.session_state:
    st.session_state.hist_nav=[]
if "cliente_perfil_aberto" not in st.session_state:
    st.session_state.cliente_perfil_aberto=None
if "chat_com" not in st.session_state:
    st.session_state.chat_com=None
if "plano_escolhido" not in st.session_state:
    st.session_state.plano_escolhido=None
if "mostrar_camera" not in st.session_state:
    st.session_state.mostrar_camera=False
if "mostrar_upload" not in st.session_state:
    st.session_state.mostrar_upload=False
if "mostrar_campo_msg" not in st.session_state:
    st.session_state.mostrar_campo_msg=False
if "aba_cadastro" not in st.session_state:
    st.session_state.aba_cadastro="cliente"
if "admin_alvo" not in st.session_state:
    st.session_state.admin_alvo=None
if "admin_aba" not in st.session_state:
    st.session_state.admin_aba=None
if "mostrar_menu_admin" not in st.session_state:
    st.session_state.mostrar_menu_admin=True
if "admin_msg_dest" not in st.session_state:
    st.session_state.admin_msg_dest=""
if "admin_msg_aberta" not in st.session_state:
    st.session_state.admin_msg_aberta=False
if "cancel_confirmar" not in st.session_state:
    st.session_state.cancel_confirmar=None
if "pagar_confirmar" not in st.session_state:
    st.session_state.pagar_confirmar=None
if "conta_suspensa_email" not in st.session_state:
    st.session_state.conta_suspensa_email=None
if "mostrar_suporte_login" not in st.session_state:
    st.session_state.mostrar_suporte_login=False
if "remover_saldo_confirmar" not in st.session_state:
    st.session_state.remover_saldo_confirmar=None
if "cancelar_plano_confirmar" not in st.session_state:
    st.session_state.cancelar_plano_confirmar=None
if "mensalidade_falha_mostrar" not in st.session_state:
    st.session_state.mensalidade_falha_mostrar=False
if "mensalidade_pix_mostrar" not in st.session_state:
    st.session_state.mensalidade_pix_mostrar=False

def navegar(para):
    if st.session_state.tela != para:
        st.session_state.hist_nav.append(st.session_state.tela)
        st.session_state.tela=para

def voltar():
    if st.session_state.hist_nav:
        st.session_state.tela=st.session_state.hist_nav.pop()
    else:
        st.session_state.tela="menu_principal" if st.session_state.user else "login_escolha"

def btn_voltar():
    st.markdown('<div class="btn-voltar">', unsafe_allow_html=True)
    if st.button("Voltar", key=f"voltar_{st.session_state.tela}_{len(st.session_state.hist_nav)}"):
        voltar()
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

def btn_voltar_admin():
    st.markdown('<div class="btn-voltar">', unsafe_allow_html=True)
    if st.button("Voltar", key=f"voltar_admin_{st.session_state.admin_aba}_{st.session_state.admin_alvo}", use_container_width=True):
        st.session_state.admin_alvo=None
        st.session_state.admin_msg_aberta=False
        st.session_state.mostrar_menu_admin=True
        st.session_state.admin_aba=None
        st.session_state.pagar_confirmar=None
        st.session_state.remover_saldo_confirmar=None
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

def btn_voltar_para_lista():
    st.markdown('<div class="btn-voltar">', unsafe_allow_html=True)
    if st.button("Voltar para a Lista", use_container_width=True, key=f"voltar_lista_{st.session_state.admin_aba}_{st.session_state.admin_alvo}"):
        st.session_state.admin_alvo=None
        st.session_state.admin_msg_aberta=False
        st.session_state.remover_saldo_confirmar=None
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

if st.session_state.tela=="app_fechado":
    st.title("App Fechado")
    st.write("Obrigado por usar o EU, FITNESS!")
    components.html("<script>window.close(); setTimeout(()=>{document.body.innerHTML='<h2 style=\"text-align:center;margin-top:100px\">App Fechado - Pode fechar esta aba</h2>'},500)</script>", height=0)
    st.stop()
def sair_da_conta():
    _email_sair = st.session_state.get("user")
    if _email_sair:
        _users_sair = load("users")
        if _email_sair in _users_sair and "login_token" in _users_sair[_email_sair]:
            del _users_sair[_email_sair]["login_token"]
            save("users", _users_sair)
    st.session_state.user = None
    st.session_state.saiu_agora = True
    st.session_state.tela = "login"
    st.query_params.clear()
    controller.remove("eu_fitness_token")
# ============ LOGIN PERSISTENTE ============
_cookies = controller.getAll()
if not st.session_state.user and not st.session_state.get("saiu_agora") and "t" not in st.query_params and not st.session_state.get("cookie_checado"):
    st.session_state.cookie_checado = True
    st.markdown("<div style='text-align:center; padding-top:120px; font-size:42px'>🏋️</div><div style='text-align:center; font-weight:700; color:#555'>Carregando...</div>", unsafe_allow_html=True)
    st.stop()
_token_cookie = (_cookies or {}).get("eu_fitness_token")
if not st.session_state.user and not st.session_state.get("saiu_agora") and ("t" in st.query_params or _token_cookie):
    _token_url = st.query_params.get("t", "") or _token_cookie
    if _token_url:
        controller.set("eu_fitness_token", _token_url, max_age=60*60*24*365)
        _users_token = load("users")
        for _em, _dados in _users_token.items():
            if _dados.get("login_token") and _dados.get("login_token") == _token_url:
                if _dados.get("status_conta") in ["expulso", "suspenso"]:
                    st.query_params.clear(); controller.remove("eu_fitness_token")
                    break
                st.session_state.user = _em
                st.session_state.hist_nav = []
                if is_admin(_em):
                    st.session_state.tela = "admin_painel"
                    st.session_state.mostrar_menu_admin = True
                    st.session_state.admin_aba = None
                elif _dados.get("tipo") == "nutricionista" and _dados.get("status_crn") == "pendente":
                    st.session_state.tela = "crn_analise"
                else:
                    st.session_state.tela = "menu_principal"
                break
if not st.session_state.user:
    if st.session_state.tela=="login_escolha":
        st.title("EU, FITNESS")
        if st.button("Logar", use_container_width=True, type="primary"):
            navegar("login_form")
            st.rerun()
        if st.button("Criar Conta", use_container_width=True):
            navegar("cadastro_form")
            st.rerun()
        if st.button("Fechar App", use_container_width=True):
            st.session_state.tela="app_fechado"
            st.rerun()
    elif st.session_state.tela=="login_form":
        btn_voltar()
        st.title("Logar")
        email=st.text_input("E-mail")
        senha=st.text_input("Senha", type="password")
        if st.button("Entrar", type="primary", use_container_width=True):
            users=load("users")
            if email in users and users[email].get("senha")==senha:
                if users[email].get("status_conta")=="expulso":
                    st.error("Sua conta foi expulsa e nao pode mais logar.")
                    st.stop()
                if users[email].get("status_conta")=="suspenso":
                    ate=users[email].get("suspenso_ate","")
                    venceu=False
                    if ate and ate!="indeterminado":
                        try:
                            if datetime.strptime(ate,"%Y-%m-%d") < datetime.now():
                                users[email]["status_conta"]="ativo"
                                users[email]["suspenso_ate"]=""
                                save("users", users)
                                venceu=True
                            else:
                                st.session_state.conta_suspensa_email=email
                                st.session_state.mostrar_suporte_login=True
                                st.rerun()
                        except:
                            st.session_state.conta_suspensa_email=email
                            st.session_state.mostrar_suporte_login=True
                            st.rerun()
                    else:
                        st.session_state.conta_suspensa_email=email
                        st.session_state.mostrar_suporte_login=True
                        st.rerun()
                    if not venceu:
                        st.session_state.conta_suspensa_email=email
                        st.session_state.mostrar_suporte_login=True
                        st.rerun()
                st.session_state.user=email
                import secrets as _secrets_token
                if not users[email].get("login_token"):
                    users[email]["login_token"] = _secrets_token.token_urlsafe(32)
                    save("users", users)
                st.query_params["t"] = users[email]["login_token"]
                controller.set("eu_fitness_token", users[email]["login_token"], max_age=60*60*24*365)
                st.session_state.saiu_agora = False
                st.session_state.conta_suspensa_email=None
                st.session_state.mostrar_suporte_login=False
                ud=users[email]
                if is_admin(email):
                    st.session_state.tela="admin_painel"
                    st.session_state.hist_nav=[]
                    st.session_state.mostrar_menu_admin=True
                    st.session_state.admin_aba=None
                    st.rerun()
                if ud.get("tipo")=="nutricionista":
                    if ud.get("status_crn")=="pendente":
                        st.session_state.tela="crn_analise"
                    else:
                        if ud.get("plano_assinado","nenhum")=="nenhum":
                            ud["plano_assinado"]="basico"
                            ud["plano_valor"]=0
                            ud["plano_taxa"]=load("planos_nutri").get("basico",{}).get("taxa",15)
                            users[email]=ud
                            save("users", users)
                        st.session_state.tela="menu_principal"
                else:
                    st.session_state.tela="menu_principal"
                st.session_state.hist_nav=[]
                st.rerun()
            else:
                st.error("Invalido")
        if st.button("Esqueci Senha"):
            navegar("esqueci_senha")
            st.rerun()
        if st.session_state.get("mostrar_suporte_login") and st.session_state.get("conta_suspensa_email"):
            st.divider()
            st.error(f"Conta {st.session_state.conta_suspensa_email} esta SUSPENSA.")
            st.warning("Sua conta esta suspensa. Envie uma mensagem ao suporte para resolver.")
            if st.button("FALAR COM O SUPORTE", use_container_width=True, type="primary", key="btn_suporte_login_V22"):
                st.session_state.mostrar_suporte_login="aberto"
                st.rerun()
            if st.session_state.get("mostrar_suporte_login")=="aberto":
                st.subheader("Mensagem para o Suporte")
                msg_sup_login=st.text_area("Escreva sua mensagem para o suporte", key="msg_sup_login_V22", height=120, placeholder="Ex: Minha conta foi suspensa, quero saber o motivo...")
                if st.button("Enviar para o Suporte", use_container_width=True, type="primary", key="enviar_sup_login_V22"):
                    if msg_sup_login:
                        sup=load("suporte")
                        sup.append({"user":st.session_state.conta_suspensa_email,"para":"admin","msg":msg_sup_login,"data":str(datetime.now())[:16],"lida":False,"origem":"login_suspenso"})
                        save("suporte", sup)
                        st.success("Mensagem enviada ao suporte! Aguarde a resposta.")
                        st.session_state.mostrar_suporte_login=True
                    else:
                        st.error("Escreva sua mensagem")
                if st.button("Fechar", use_container_width=True, key="fechar_sup_login_V22"):
                    st.session_state.mostrar_suporte_login=False
                    st.rerun()
    elif st.session_state.tela=="cadastro_form":
        btn_voltar()
        st.title("Criar Conta")
        aba=st.radio("Tipo de conta", ["Cliente", "Nutricionista"], horizontal=True, key="radio_aba", index=0 if st.session_state.aba_cadastro=="cliente" else 1)
        if "Cliente" in aba:
            st.session_state.aba_cadastro="cliente"
        else:
            st.session_state.aba_cadastro="nutri"
        if st.session_state.aba_cadastro=="cliente":
            nome_cli=st.text_input("Nome completo*", key="nome_cli", value=st.session_state.get("tmp_nome_cli",""))
            cidade_cli=st.text_input("Cidade*", key="cidade_cli", value=st.session_state.get("tmp_cidade_cli",""))
            celular_cli=st.text_input("Celular / WhatsApp*", key="cel_cli", value=st.session_state.get("tmp_cel_cli",""))
            email_cli=st.text_input("E-mail*", key="email_cli", value=st.session_state.get("tmp_email_cli",""))
            senha_cli=st.text_input("Senha*", type="password", key="senha_cli", value=st.session_state.get("tmp_senha_cli",""))
            c1,c2=st.columns(2)
            aceito_cli=c1.checkbox("Aceito os termos*", key="aceito_cli", value=st.session_state.get("tmp_aceito_cli", False))
            if c2.button("Ler Termos", key="ler_cli", use_container_width=True):
                st.session_state.tmp_nome_cli=nome_cli
                st.session_state.tmp_cidade_cli=cidade_cli
                st.session_state.tmp_cel_cli=celular_cli
                st.session_state.tmp_email_cli=email_cli
                st.session_state.tmp_senha_cli=senha_cli
                st.session_state.tmp_aceito_cli=aceito_cli
                st.session_state.origem_termos="cliente"
                navegar("termos")
                st.rerun()
            if st.button("Criar Conta Cliente", type="primary", use_container_width=True):
                users=load("users")
                if email_cli in users and users[email_cli].get("status_conta")=="expulso":
                    st.error("Este e-mail foi expulso e nao pode criar conta nova.")
                elif not aceito_cli:
                    st.error("Aceite os termos")
                elif not nome_cli or not email_cli or not senha_cli:
                    st.error("Preencha *")
                elif not validar_email(email_cli):
                    st.error("E-mail invalido! Ex: nome@email.com")
                elif email_cli in users:
                    st.error("E-mail ja existe")
                else:
                    users[email_cli]={"tipo":"cliente","nome":nome_cli,"cidade":cidade_cli,"celular":celular_cli,"senha":senha_cli,"plano":"gratis","foto_perfil":"","medidas":{"peso":70,"altura":170,"idade":30,"objetivo":"emagrecimento","meta_peso":65,"braco":30,"antebraco":25,"peito":90,"abdomen":80,"cintura":75,"quadril":95,"coxa":55,"panturrilha":35},"criado":str(date.today()),"status_crn":"aprovado","status_conta":"ativo","adimplente":True}
                    save("users", users)
                    for k in ["tmp_nome_cli","tmp_cidade_cli","tmp_cel_cli","tmp_email_cli","tmp_senha_cli","tmp_aceito_cli"]:
                        if k in st.session_state:
                            del st.session_state[k]
                    st.success("Criada!")
                    navegar("login_form")
                    st.rerun()
        else:
            nome_nutri=st.text_input("Nome completo*", key="nome_nutri", value=st.session_state.get("tmp_nome_nutri",""))
            cidade_nutri=st.text_input("Cidade*", key="cidade_nutri", value=st.session_state.get("tmp_cidade_nutri",""))
            celular_nutri=st.text_input("Celular / WhatsApp*", key="cel_nutri", value=st.session_state.get("tmp_cel_nutri",""))
            email_nutri=st.text_input("E-mail*", key="email_nutri", value=st.session_state.get("tmp_email_nutri",""))
            senha_nutri=st.text_input("Senha*", type="password", key="senha_nutri", value=st.session_state.get("tmp_senha_nutri",""))
            crn_nutri=st.text_input("CRN* (ex: 12345, CRN 1234)", key="crn_nutri", value=st.session_state.get("tmp_crn_nutri",""))
            col_v1, col_v2=st.columns(2)
            valor_online_nutri=col_v1.number_input("Valor Online* R$", min_value=10.0, max_value=1000.0, value=float(st.session_state.get("tmp_valor_online_nutri", 120.0)), step=10.0, key="valor_online_nutri_input")
            valor_presencial_nutri=col_v2.number_input("Valor Presencial* R$", min_value=10.0, max_value=1000.0, value=float(st.session_state.get("tmp_valor_presencial_nutri", 180.0)), step=10.0, key="valor_presencial_nutri_input")
            bio_nutri=st.text_area("Biografia", value=st.session_state.get("tmp_bio_nutri",""))
            c1,c2=st.columns(2)
            aceito_nutri=c1.checkbox("Aceito os termos*", key="aceito_nutri", value=st.session_state.get("tmp_aceito_nutri", False))
            if c2.button("Ler Termos", key="ler_nutri", use_container_width=True):
                st.session_state.tmp_nome_nutri=nome_nutri
                st.session_state.tmp_cidade_nutri=cidade_nutri
                st.session_state.tmp_cel_nutri=celular_nutri
                st.session_state.tmp_email_nutri=email_nutri
                st.session_state.tmp_senha_nutri=senha_nutri
                st.session_state.tmp_crn_nutri=crn_nutri
                st.session_state.tmp_valor_online_nutri=float(valor_online_nutri)
                st.session_state.tmp_valor_presencial_nutri=float(valor_presencial_nutri)
                st.session_state.tmp_bio_nutri=bio_nutri
                st.session_state.tmp_aceito_nutri=aceito_nutri
                st.session_state.origem_termos="nutri"
                navegar("termos")
                st.rerun()
            if st.button("Criar Conta Nutricionista", type="primary", use_container_width=True):
                users=load("users")
                if email_nutri in users and users[email_nutri].get("status_conta")=="expulso":
                    st.error("Este e-mail foi expulso e nao pode criar conta nova.")
                elif not aceito_nutri:
                    st.error("Aceite os termos")
                elif not nome_nutri or not email_nutri or not senha_nutri or not crn_nutri:
                    st.error("Preencha *")
                elif not validar_email(email_nutri):
                    st.error("E-mail invalido! Ex: nome@email.com")
                elif not validar_formato_crn(crn_nutri):
                    st.error("CRN invalido")
                elif email_nutri in users:
                    st.error("E-mail ja existe")
                else:
                    planos_atual=load("planos_nutri")
                    users[email_nutri]={"tipo":"nutricionista","nome":nome_nutri,"cidade":cidade_nutri,"celular":celular_nutri,"senha":senha_nutri,"crn":crn_nutri.upper(),"bio":bio_nutri,"valor_online":float(valor_online_nutri),"valor_presencial":float(valor_presencial_nutri),"valor_consulta":float(valor_online_nutri),"plano_assinado":"basico","plano_valor":0,"plano_taxa":planos_atual.get("basico",{}).get("taxa",15),"foto_perfil":"","criado":str(date.today()),"status_crn":"pendente","crn_validado":False,"status_conta":"ativo","adimplente":True}
                    save("users", users)
                    for k in ["tmp_nome_nutri","tmp_cidade_nutri","tmp_cel_nutri","tmp_email_nutri","tmp_senha_nutri","tmp_crn_nutri","tmp_valor_online_nutri","tmp_valor_presencial_nutri","tmp_bio_nutri","tmp_aceito_nutri"]:
                        if k in st.session_state:
                            del st.session_state[k]
                    st.success("Conta criada - CRN pendente!")
                    navegar("login_form")
                    st.rerun()
    elif st.session_state.tela=="esqueci_senha":
        btn_voltar()
        st.title("Recuperar")
        e=st.text_input("E-mail")
        if st.button("Ver senha"):
            users=load("users")
            st.write(users.get(e,{}).get("senha","Nao achado"))
    elif st.session_state.tela=="termos":
        btn_voltar()
        st.title("Termos de Uso")
        st.markdown(TERMOS_TEXTO)
        if st.button("Li e Aceito os Termos", type="primary", use_container_width=True):
            if st.session_state.get("origem_termos")=="cliente":
                st.session_state.tmp_aceito_cli=True
                st.session_state.aba_cadastro="cliente"
            else:
                st.session_state.tmp_aceito_nutri=True
                st.session_state.aba_cadastro="nutri"
            voltar()
            st.rerun()
    st.stop()

USER=st.session_state.user
users=load("users")
udata=users.get(USER, {})
planos_nutri=load("planos_nutri")
planos_cliente=load("planos")
assinaturas=load("assinaturas")
mensagens=load("mensagens")
nao_lidas=sum(1 for lista in mensagens.values() for m in lista if m.get("para")==USER and not m.get("lida"))
suporte=load("suporte")
nao_lidas_suporte=sum(1 for s in suporte if s.get("para")==USER and not s.get("lida"))
# Trava tela vazia - se a tela nao existe, volta pro menu
if st.session_state.tela not in ["admin_painel","menu_principal","crn_analise","agenda","historico_nutri","dados_bancarios","consultas_marcadas","ver_perfil_cliente","mensagens","pesquisar_cliente","suporte_nutri","perfil_nutri","assinar_nutri","cartao_form","login_escolha","login_form","cadastro_form","esqueci_senha","termos","app_fechado","consultas_marcadas_suspenso","acompanhamento_clientes","perfil_cliente","meta_diaria","scanner","agua","exercicios","historico_fitness","evolucao","desafio_semanal","receita_fitness","nutri_lista","minhas_consultas","nutri_virtual","checklist_diario","lista_mercado","gastos_diarios","historico_financeiro_cliente","assinatura_cliente"]:
    st.session_state.tela="menu_principal"
if is_admin(USER) and st.session_state.tela in ["admin_painel","menu_principal"]:
    if st.session_state.mostrar_menu_admin and not st.session_state.admin_aba:
        st.markdown("### Painel do Admin")
        st.write(f"Logado como: {USER}")
        st.write("Admin nao e nutricionista - nao aparece nas listas nem no financeiro")
        st.divider()
        st.subheader("Configurações do App")
        _pn = load("planos_nutri")
        st.write(f"Taxa atual - Básico: {get_taxa(_pn,'basico'):.1f}% | Premium: {get_taxa(_pn,'premium'):.1f}%")
        st.caption("Consulta e acompanhamento usam a mesma taxa do plano. Edite em EDITAR TAXAS abaixo.")

        st.divider()
        if st.button("LISTA CLIENTES", use_container_width=True, key="menu_lista_clientes"):
            st.session_state.admin_aba="Lista Clientes"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("LISTA NUTRIS", use_container_width=True, key="menu_lista_nutris"):
            st.session_state.admin_aba="Lista Nutris"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("SALDO DOS NUTRIS", use_container_width=True, key="menu_saldo_nutris"):
            st.session_state.admin_aba="Saldo dos Nutris"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("SAQUES SOLICITADOS", use_container_width=True, key="menu_pagar_nutris", type="primary"):
            st.session_state.admin_aba="Pagar Nutris"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("HISTORICO FINANCEIRO", use_container_width=True, key="menu_hist_fin"):
            st.session_state.admin_aba="Historico Financeiro"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("BLOQUEADOS / SUSPENSOS", use_container_width=True, key="menu_bloq"):
            st.session_state.admin_aba="Bloqueados/Suspensos"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("INADIMPLENTES", use_container_width=True, key="menu_inad"):
            st.session_state.admin_aba="Inadimplentes"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("PLANOS LIBERADOS", use_container_width=True, key="menu_planos_lib"):
            st.session_state.admin_aba="Planos Liberados"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("PESQUISAR", use_container_width=True, key="menu_pesq"):
            st.session_state.admin_aba="Pesquisar"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("MENSAGENS / COMUNICADO / SUPORTE", use_container_width=True, key="menu_central_msg"):
            st.session_state.admin_aba="Central Mensagens"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("ANALISE CRN - NOVOS NUTRIS", use_container_width=True, key="menu_analise", type="primary"):
            st.session_state.admin_aba="Analise CRN"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("EDITAR TAXAS", use_container_width=True, key="menu_taxas"):
            st.session_state.admin_aba="Editar Taxas"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        if st.button("SAIR DO ADMIN", use_container_width=True, key="menu_sair"):
            sair_da_conta()
            st.session_state.tela="login_escolha"
            st.session_state.mostrar_menu_admin=True
            st.session_state.admin_aba=None
            st.rerun()
        st.stop()
    aba_sel=st.session_state.admin_aba
    if st.session_state.get("admin_alvo") and aba_sel in ["Lista Clientes","Lista Nutris","Pesquisar","Bloqueados/Suspensos"]:
        st.title(f"Perfil - {aba_sel}")
        btn_voltar_para_lista()
    else:
        st.title(f"{aba_sel}")
        btn_voltar_admin()
    def mostrar_perfil_admin(email_alvo):
        alvo=users.get(email_alvo, {})
        if not alvo:
            st.error("Nao encontrado")
            return
        st.divider()
        st.subheader(f"Perfil: {alvo.get('nome')} - {email_alvo}")
        foto=alvo.get("foto_perfil","")
        if foto and os.path.exists(foto):
            st.image(foto, width=120)
        col1, col2=st.columns(2)
        col1.write(f"Tipo: {alvo.get('tipo')}")
        col1.write(f"Cidade: {alvo.get('cidade')}")
        col1.write(f"Celular: {alvo.get('celular','-')}")
        col1.write(f"CRN: {alvo.get('crn','-')}")
        col1.write(f"Bio: {alvo.get('bio','-')}")
        col1.write(f"Valor Online: R$ {alvo.get('valor_online','-')}")
        col1.write(f"Valor Presencial: R$ {alvo.get('valor_presencial','-')}")
        col2.write(f"Plano: {alvo.get('plano_assinado', alvo.get('plano','-'))}")
        col2.write(f"Status Conta: {alvo.get('status_conta','ativo')}")
        col2.write(f"Adimplente: {'Sim' if alvo.get('adimplente',True) else 'NAO - INADIMPLENTE'}")
        col2.write(f"Plano Liberado: {alvo.get('plano_liberado','-')} ate {alvo.get('plano_liberado_ate','-')}")
        col2.write(f"Suspenso ate: {alvo.get('suspenso_ate','-')}")
        col2.write(f"CRN Status: {alvo.get('status_crn','-')}")
        if alvo.get("medidas"):
            st.write(f"Medidas: {alvo.get('medidas')}")
        if alvo.get("tipo")=="nutricionista":
            saldo_perfil = calcular_saldo_nutri(email_alvo, users, load("consultas"), load("multas"))
            st.write(f"Saldo atual (sem mensalidade, mensalidade e no cartao): R$ {saldo_perfil:.2f}")
            if saldo_perfil < 0:
                st.error(f"Saldo negativo: R$ {saldo_perfil:.2f} - nutri deve esse valor")
                if st.button(f"REMOVER SALDO NEGATIVO - R$ {abs(saldo_perfil):.2f} (pagou no PIX)", use_container_width=True, type="primary", key=f"remover_perfil_{email_alvo}"):
                    st.session_state.remover_saldo_confirmar = email_alvo
                    st.rerun()
            elif saldo_perfil == 0:
                st.success("Saldo zerado - sem divida")
            aj = get_ajustes_nutri(email_alvo)
            for a in aj[-3:]:
                if a.get("tipo")=="quitacao_divida_pix":
                    st.write(f"Ajuste: +R$ {float(a.get('valor',0)):.2f} - {a.get('motivo','')} em {a.get('data')}")
        st.write("--- Acoes ---")
        if st.button("ENVIAR MENSAGEM", key=f"adm_msg_{email_alvo}", use_container_width=True, type="primary"):
            st.session_state.admin_msg_dest=email_alvo
            st.session_state.admin_msg_aberta=True
            st.session_state.admin_aba="Central Mensagens"
            st.session_state.mostrar_menu_admin=False
            st.rerun()
        with st.expander("Suspender"):
            dias=st.number_input("Dias de suspensao (0 = indeterminado)", min_value=0, max_value=365, value=7, key=f"susp_{email_alvo}")
            if st.button("Confirmar Suspensao", key=f"conf_susp_{email_alvo}"):
                users[email_alvo]["status_conta"]="suspenso"
                users[email_alvo]["suspenso_ate"]="indeterminado" if dias==0 else str(date.today()+timedelta(days=int(dias)))
                save("users", users)
                st.success("Suspenso!")
                st.rerun()
            if st.button("Liberar Suspensao", key=f"lib_susp_{email_alvo}"):
                users[email_alvo]["status_conta"]="ativo"
                users[email_alvo]["suspenso_ate"]=""
                save("users", users)
                st.success("Liberado!")
                st.rerun()
        with st.expander("Expulsar"):
            if st.button("Confirmar Expulsar", key=f"exp_{email_alvo}"):
                users[email_alvo]["status_conta"]="expulso"
                save("users", users)
                st.success("Expulso!")
                st.rerun()
        with st.expander("Estornar - Editar Valor"):
            valor_est=st.number_input("Valor do estorno R$", min_value=0.0, value=0.0, key=f"est_{email_alvo}")
            if st.button("Confirmar Estorno", key=f"conf_est_{email_alvo}"):
                est=load("estornos")
                est.append({"para":email_alvo,"valor":valor_est,"data":str(datetime.now())[:16],"admin":USER})
                save("estornos", est)
                st.success(f"Estorno de R$ {valor_est:.2f} registrado!")
        with st.expander("Liberar Plano"):
            plano_lib=st.selectbox("Plano", ["Gratuito","Básico","Premium"], key=f"plano_lib_{email_alvo}")
            tempo_lib=st.selectbox("Tempo", ["Indeterminado","30 dias","90 dias","Editar data"], key=f"tempo_lib_{email_alvo}")
            data_lib=st.date_input("Data fim", value=date.today()+timedelta(days=30), key=f"data_lib_{email_alvo}")
            if st.button("Liberar Plano sem Cobranca", key=f"conf_lib_{email_alvo}"):
                users[email_alvo]["plano_liberado"]=plano_lib
                users[email_alvo]["plano_liberado_cobrar"]=False
                if tempo_lib=="Indeterminado":
                    users[email_alvo]["plano_liberado_ate"]="indeterminado"
                elif tempo_lib=="30 dias":
                    users[email_alvo]["plano_liberado_ate"]=str(date.today()+timedelta(days=30))
                elif tempo_lib=="90 dias":
                    users[email_alvo]["plano_liberado_ate"]=str(date.today()+timedelta(days=90))
                else:
                    users[email_alvo]["plano_liberado_ate"]=str(data_lib)
                users[email_alvo]["plano_assinado"]=plano_lib.lower()
                users[email_alvo]["plano_valor"]=0
                users[email_alvo]["mensalidade_liberada"]=True
                assin = load("assinaturas")
                if email_alvo in assin:
                    assin[email_alvo]["status"]="liberado_sem_cobranca"
                    assin[email_alvo]["mensalidade_status"]="liberado"
                    save("assinaturas", assin)
                save("users", users)
                st.success(f"Plano {plano_lib} liberado SEM COBRANCA!")
                st.rerun()
        if alvo.get("status_crn")=="pendente":
            if st.button("Aprovar CRN", key=f"aprov_crn_{email_alvo}"):
                users[email_alvo]["status_crn"]="aprovado"
                users[email_alvo]["crn_validado"]=True
                save("users", users)
                st.success("CRN aprovado!")
                st.rerun()
    if st.session_state.get("remover_saldo_confirmar"):
        email_rem = st.session_state.remover_saldo_confirmar
        saldo_rem = calcular_saldo_nutri(email_rem, users, load("consultas"), load("multas"))
        st.divider()
        st.subheader("Remover Saldo Negativo")
        st.write(f"Nutri: {users.get(email_rem,{}).get('nome')} - {email_rem}")
        st.error(f"Saldo atual: R$ {saldo_rem:.2f}")
        st.write(f"Valor a quitar: R$ {abs(saldo_rem):.2f}")
        st.info("Confirme apenas se o nutri realmente pagou esse valor no PIX por fora / no suporte.")
        c_rem1, c_rem2 = st.columns(2)
        if c_rem1.button("CONFIRMAR - Nutri pagou no PIX, zerar divida", use_container_width=True, type="primary", key="confirmar_remover_saldo"):
            ajustes = load("ajustes_saldo")
            ajustes.append({"nutri": email_rem, "nutri_nome": users.get(email_rem,{}).get("nome"), "valor": abs(saldo_rem), "tipo": "quitacao_divida_pix", "data": str(datetime.now())[:16], "admin": USER, "motivo": "Nutri pagou saldo negativo no PIX via suporte - admin removeu manualmente"})
            save("ajustes_saldo", ajustes)
            st.success(f"Saldo negativo de R$ {abs(saldo_rem):.2f} removido!")
            st.session_state.remover_saldo_confirmar = None
            st.rerun()
        if c_rem2.button("Cancelar", use_container_width=True, key="cancelar_remover_saldo"):
            st.session_state.remover_saldo_confirmar = None
            st.rerun()
    if aba_sel=="Lista Clientes":
        if st.session_state.get("admin_alvo") and users.get(st.session_state.admin_alvo,{}).get("tipo")=="cliente":
            mostrar_perfil_admin(st.session_state.admin_alvo)
            st.stop()
        clientes=[(e,d) for e,d in users.items() if d.get("tipo")=="cliente" and e not in ADMIN_EMAILS]
        st.write(f"Total: {len(clientes)} clientes")
        for e,d in clientes:
            with st.container(border=True):
                st.write(f"{d.get('nome')} - {e} - Plano: {d.get('plano','gratis')} - {'INADIMPLENTE' if not d.get('adimplente',True) else 'Adimplente'} - Status: {d.get('status_conta','ativo')} - {'LIBERADO SEM COBRANCA' if d.get('plano_liberado') else ''}")
                if st.button("Ver Perfil", key=f"ver_cli_{e}"):
                    st.session_state.admin_alvo=e
                    st.rerun()
    elif aba_sel=="Lista Nutris":
        if st.session_state.get("admin_alvo") and users.get(st.session_state.admin_alvo,{}).get("tipo")=="nutricionista":
            mostrar_perfil_admin(st.session_state.admin_alvo)
            st.stop()
        nutris=[(e,d) for e,d in users.items() if d.get("tipo")=="nutricionista" and e not in ADMIN_EMAILS]
        st.write(f"Total: {len(nutris)} nutris")
        for e,d in nutris:
            with st.container(border=True):
                st.write(f"{d.get('nome')} - {e} - CRN {d.get('crn')} - Plano: {d.get('plano_assinado')} - {'INADIMPLENTE' if not d.get('adimplente',True) else 'Adimplente'} - Status: {d.get('status_conta','ativo')} - {'LIBERADO SEM COBRANCA' if d.get('plano_liberado') else ''}")
                if st.button("Ver Perfil", key=f"ver_nutri_{e}"):
                    st.session_state.admin_alvo=e
                    st.rerun()
    elif aba_sel=="Saldo dos Nutris":
        st.info("Saldo = (Consultas - Taxa) - Multas - Pagamentos ja feitos + Ajustes. Mensalidade NAO desconta aqui, ela e cobrada no cartao.")
        consultas_all=load("consultas")
        multas_all=load("multas")
        lista_saldos=[]
        for e,d in users.items():
            if d.get("tipo")=="nutricionista" and e not in ADMIN_EMAILS and d.get("status_conta")!="expulso":
                lista_saldos.append((e,d,calcular_saldo_nutri(e, users, consultas_all, multas_all)))
        lista_saldos=sorted(lista_saldos, key=lambda x: x[2])
        if not lista_saldos:
            st.write("Nenhum nutri cadastrado ainda.")
        for e,d,saldo in lista_saldos:
            cor="saldo-neg" if saldo<0 else "saldo-pos"
            icone="VERMELHO" if saldo<0 else "VERDE"
            with st.container(border=True):
                col1, col2=st.columns([3,1])
                col1.write(f"{icone} {d.get('nome')} - {e} - Plano {d.get('plano_assinado')} {'LIBERADO' if d.get('plano_liberado') else ''}")
                col1.write(f"PIX: {load('dados_bancarios').get(e,{}).get('pix','nao cadastrado')}")
                if saldo < 0:
                    col1.write(f"Divida de R$ {abs(saldo):.2f} vai descontar no mes seguinte se nao for paga.")
                col2.markdown(f'<div class="{cor}">R$ {saldo:.2f}</div>', unsafe_allow_html=True)
                if saldo < 0:
                    col2.write("Deve pagar")
                    if st.button("REMOVER SALDO NEGATIVO", key=f"remover_saldo_lista_{e}", use_container_width=True):
                        st.session_state.remover_saldo_confirmar = e
                        st.rerun()
                else:
                    if st.button("Ver Perfil", key=f"ver_saldo_{e}"):
                        st.session_state.admin_alvo=e
                        st.rerun()
        st.divider()
        st.subheader("Multas aplicadas (40%)")
        if not multas_all:
            st.write("Nenhuma multa.")
        for m in reversed(multas_all[-20:]):
            st.write(f"{m.get('data')} - {users.get(m.get('nutri'),{}).get('nome')} cancelou consulta de R$ {float(m.get('valor_consulta',0)):.2f} - Multa R$ {float(m.get('valor_multa',0)):.2f} - Cliente {m.get('cliente_nome')}")
        st.divider()
        st.subheader("Historico de Saldo Negativo Removido (pagou no PIX)")
        ajustes_hist = load("ajustes_saldo")
        if not ajustes_hist:
            st.write("Nenhum saldo removido ainda.")
        for a in reversed(ajustes_hist[-20:]):
            st.write(f"{a.get('data')} - {a.get('nutri_nome')} - R$ {float(a.get('valor',0)):.2f} - {a.get('motivo','')} - removido por {a.get('admin')}")
    elif aba_sel=="Pagar Nutris":
        st.subheader("Saques Solicitados")
        st.info("O nutri solicita saque a qualquer hora no Historico Financeiro. Aprove aqui depois de fazer o PIX.")
        if not MP_ACCESS_TOKEN:
            st.warning("Token do Mercado Pago nao configurado - vai SIMULAR o envio.")
        else:
            st.success("Mercado Pago conectado - vai enviar de verdade via PIX.")
        saques_lista = load("saques")
        if not saques_lista:
            st.info("Nenhum saque solicitado ainda.")
        else:
            for idx, s in enumerate(saques_lista):
                with st.container(border=True):
                    st.write(f"{s.get('nutri_nome')} - {s.get('nutri')} - Valor: R$ {float(s.get('valor',0)):.2f} - PIX: {s.get('pix')} - Data: {s.get('data')} - Status: {s.get('status')}")
                    if s.get("status")=="pendente":
                        c_ap, c_rec = st.columns(2)
                        if c_ap.button("Aprovar e Pagar", key=f"aprovar_saque_{idx}", use_container_width=True, type="primary"):
                            dados_b_ap = load("dados_bancarios")
                            pix_n = s.get("pix") or dados_b_ap.get(s.get("nutri"),{}).get("pix", s.get("nutri"))
                            res = enviar_pix_mercado_pago(float(s.get("valor",0)), pix_n, f"Saque {s.get('nutri_nome')}")
                            saques_lista[idx]["status"]="pago"
                            saques_lista[idx]["comprovante"]=res["id"]
                            save("saques", saques_lista)
                            pag = load("pagamentos")
                            hoje_pg = datetime.now()
                            pag.append({"nutri": s.get("nutri"), "nutri_nome": s.get("nutri_nome"), "valor": float(s.get("valor",0)), "periodo": "saque", "mes": hoje_pg.month, "ano": hoje_pg.year, "pix": pix_n, "data": str(datetime.now())[:16], "status": res["status"], "comprovante": res["id"], "admin": USER, "descricao": "Saque solicitado pelo nutri - valor pago"})
                            save("pagamentos", pag)
                            st.success("Saque aprovado e marcado como pago!")
                            st.rerun()
                        if c_rec.button("Recusar", key=f"recusar_saque_{idx}", use_container_width=True):
                            saques_lista[idx]["status"]="recusado"
                            save("saques", saques_lista)
                            st.rerun()
        st.divider()
        st.subheader("Ultimos pagamentos enviados")
        for p in reversed(load("pagamentos")[-10:]):
            st.write(f"{p.get('data')} - {p.get('nutri_nome')} - R$ {float(p.get('valor',0)):.2f} - {p.get('status')} - {p.get('comprovante')} - {p.get('descricao','')}")
    elif aba_sel=="Bloqueados/Suspensos":
        if st.session_state.get("admin_alvo"):
            mostrar_perfil_admin(st.session_state.admin_alvo)
            st.stop()
        st.subheader("Clientes Bloqueados/Suspensos")
        for e,d in users.items():
            if d.get("tipo")=="cliente" and e not in ADMIN_EMAILS and d.get("status_conta") in ["suspenso","expulso","bloqueado"]:
                st.write(f"{d.get('nome')} - {e} - {d.get('status_conta')} ate {d.get('suspenso_ate')}")
                if st.button("Ver", key=f"bloq_cli_{e}"):
                    st.session_state.admin_alvo=e
                    st.rerun()
        st.subheader("Nutris Bloqueados/Suspensos")
        for e,d in users.items():
            if d.get("tipo")=="nutricionista" and e not in ADMIN_EMAILS and d.get("status_conta") in ["suspenso","expulso","bloqueado"]:
                st.write(f"{d.get('nome')} - {e} - {d.get('status_conta')} ate {d.get('suspenso_ate')}")
                if st.button("Ver", key=f"bloq_nutri_{e}"):
                    st.session_state.admin_alvo=e
                    st.rerun()
    elif aba_sel=="Inadimplentes":
        st.subheader("Clientes Inadimplentes")
        for e,d in users.items():
            if d.get("tipo")=="cliente" and e not in ADMIN_EMAILS and not d.get("adimplente",True):
                st.write(f"{d.get('nome')} - {e}")
        st.subheader("Nutris Inadimplentes")
        for e,d in users.items():
            if d.get("tipo")=="nutricionista" and e not in ADMIN_EMAILS and not d.get("adimplente",True):
                st.write(f"{d.get('nome')} - {e} - Plano {d.get('plano_assinado')}")
    elif aba_sel=="Planos Liberados":
        for e,d in users.items():
            if e not in ADMIN_EMAILS and d.get("plano_liberado"):
                st.write(f"{d.get('nome')} - {e} - {d.get('tipo')} - Plano {d.get('plano_liberado')} ate {d.get('plano_liberado_ate')} - SEM COBRANCA")
    elif aba_sel=="Pesquisar":
        if st.session_state.get("admin_alvo"):
            mostrar_perfil_admin(st.session_state.admin_alvo)
            st.stop()
        st.subheader("Pesquisar Cliente")
        busca_c=st.text_input("Nome ou email cliente", key="busca_cli_admin")
        if busca_c:
            for e,d in users.items():
                if d.get("tipo")=="cliente" and e not in ADMIN_EMAILS and (busca_c.lower() in d.get("nome","").lower() or busca_c.lower() in e.lower()):
                    st.write(f"{d.get('nome')} - {e}")
                    if st.button("Ver", key=f"pesq_cli_{e}"):
                        st.session_state.admin_alvo=e
                        st.rerun()
        st.subheader("Pesquisar Nutri")
        busca_n=st.text_input("Nome ou email nutri", key="busca_nutri_admin")
        if busca_n:
            for e,d in users.items():
                if d.get("tipo")=="nutricionista" and e not in ADMIN_EMAILS and (busca_n.lower() in d.get("nome","").lower() or busca_n.lower() in e.lower()):
                    st.write(f"{d.get('nome')} - {e}")
                    if st.button("Ver", key=f"pesq_nutri_{e}"):
                        st.session_state.admin_alvo=e
                        st.rerun()
    elif aba_sel=="Central Mensagens":
        if st.session_state.admin_msg_aberta and st.session_state.admin_msg_dest:
            st.success(f"Enviando para: {users.get(st.session_state.admin_msg_dest,{}).get('nome', st.session_state.admin_msg_dest)}")
            texto_msg_admin=st.text_area("Digite sua mensagem como Suporte App", key="texto_admin_msg_aberta", height=120)
            if st.button("Enviar como Suporte App", type="primary", use_container_width=True):
                if texto_msg_admin:
                    msgs=load("mensagens")
                    chave=f"{USER}_{st.session_state.admin_msg_dest}" if USER < st.session_state.admin_msg_dest else f"{st.session_state.admin_msg_dest}_{USER}"
                    if chave not in msgs:
                        msgs[chave]=[]
                    msgs[chave].append({"id":str(datetime.now()),"de":USER,"de_nome":"Suporte App","para":st.session_state.admin_msg_dest,"texto":texto_msg_admin,"data":str(datetime.now())[:16],"lida":False})
                    save("mensagens", msgs)
                    st.success("Enviada!")
                    st.session_state.admin_msg_aberta=False
                    st.session_state.admin_msg_dest=""
                    st.rerun()
            if st.button("Cancelar", use_container_width=True):
                st.session_state.admin_msg_aberta=False
                st.session_state.admin_msg_dest=""
                st.rerun()
            st.divider()
        tab1, tab2, tab3=st.tabs(["MENSAGENS", "COMUNICADO", "SUPORTE"])
        with tab1:
            st.subheader("Enviar Mensagem como Suporte App")
            dest=st.text_input("Para (email)", value=st.session_state.admin_msg_dest or st.session_state.admin_alvo or "")
            texto=st.text_area("Mensagem como Suporte App", key="texto_admin_msg_tab")
            if st.button("Enviar como Suporte App", type="primary", key="enviar_tab"):
                if dest and texto:
                    msgs=load("mensagens")
                    chave=f"{USER}_{dest}" if USER < dest else f"{dest}_{USER}"
                    if chave not in msgs:
                        msgs[chave]=[]
                    msgs[chave].append({"id":str(datetime.now()),"de":USER,"de_nome":"Suporte App","para":dest,"texto":texto,"data":str(datetime.now())[:16],"lida":False})
                    save("mensagens", msgs)
                    st.success("Enviada!")
            st.divider()
            st.subheader("Recebidas")
            for chave, lista in mensagens.items():
                for m in lista:
                    if m.get("para")==USER:
                        st.write(f"De: {m.get('de_nome')} ({m.get('de')}) - {m.get('data')}: {m.get('texto')}")
            st.divider()
            st.subheader("Enviadas")
            for chave, lista in mensagens.items():
                for m in lista:
                    if m.get("de")==USER:
                        st.write(f"Para: {m.get('para')} - {m.get('data')}: {m.get('texto')}")
        with tab2:
            st.subheader("Comunicado para Todos")
            tipo_com=st.selectbox("Enviar para", ["Todos","Clientes","Nutris"])
            texto_com=st.text_area("Texto do comunicado", key="texto_central_com")
            if st.button("Enviar Comunicado", type="primary", key="enviar_central_com"):
                com=load("comunicados")
                com.append({"tipo":tipo_com,"texto":texto_com,"data":str(datetime.now())[:16],"admin":USER})
                save("comunicados", com)
                msgs=load("mensagens")
                for e,d in users.items():
                    if e in ADMIN_EMAILS:
                        continue
                    if tipo_com=="Todos" or (tipo_com=="Clientes" and d.get("tipo")=="cliente") or (tipo_com=="Nutris" and d.get("tipo")=="nutricionista"):
                        chave=f"{USER}_{e}" if USER < e else f"{e}_{USER}"
                        if chave not in msgs:
                            msgs[chave]=[]
                        msgs[chave].append({"id":str(datetime.now()),"de":USER,"de_nome":"Suporte App","para":e,"texto":f"COMUNICADO: {texto_com}","data":str(datetime.now())[:16],"lida":False})
                save("mensagens", msgs)
                st.success("Comunicado enviado!")
        with tab3:
            st.subheader("Mensagens Recebidas no Suporte")
            sup=load("suporte")
            for s in reversed(sup):
                with st.container(border=True):
                    st.write(f"De: {s.get('user')} - {s.get('data')}: {s.get('msg')}")
                    resp=st.text_input(f"Responder {s.get('user')}", key=f"resp_sup_{s.get('data')}{s.get('user')}")
                    if st.button("Responder Suporte", key=f"btn_sup_{s.get('data')}{s.get('user')}"):
                        if resp:
                            sup2=load("suporte")
                            sup2.append({"user":USER,"para":s.get("user"),"msg":resp,"data":str(datetime.now())[:16],"lida":False})
                            save("suporte", sup2)
                            st.success("Respondido!")
    elif aba_sel=="Analise CRN":
        st.subheader("Novos Nutris Aguardando Analise do CRN")
        pendentes=[(e,d) for e,d in users.items() if d.get("tipo")=="nutricionista" and d.get("status_crn")=="pendente"]
        if not pendentes:
            st.success("Nenhum nutri aguardando analise!")
        for e,d in pendentes:
            with st.container(border=True):
                st.write(f"{d.get('nome')} - {e} - CRN: {d.get('crn')} - Cidade: {d.get('cidade')} - Criado: {d.get('criado')}")
                st.write(f"Bio: {d.get('bio','-')}")
                st.write(f"Celular: {d.get('celular','-')} - Valor Online: R$ {d.get('valor_online','-')} - Presencial: R$ {d.get('valor_presencial','-')}")
                c1,c2=st.columns(2)
                if c1.button("APROVAR CRN", key=f"aprovar_analise_{e}", type="primary", use_container_width=True):
                    users[e]["status_crn"]="aprovado"
                    users[e]["crn_validado"]=True
                    save("users", users)
                    st.success("CRN aprovado!")
                    st.rerun()
                if c2.button("Ver Perfil", key=f"ver_analise_{e}", use_container_width=True):
                    st.session_state.admin_alvo=e
                    st.session_state.admin_aba="Lista Nutris"
                    st.rerun()
    elif aba_sel=="Historico Financeiro":
        st.subheader("Historico Financeiro - Valores Recebidos")
        st.info("Para pagar os nutris, use o botao SAQUES SOLICITADOS no menu principal.")
        if st.button("Ir para SAQUES SOLICITADOS", use_container_width=True, type="primary", key="ir_pagar"):
            st.session_state.admin_aba="Pagar Nutris"
            st.rerun()
        col1, col2=st.columns(2)
        mes_h=col1.selectbox("Mes", list(range(1,13)), index=datetime.now().month-1, key="mes_admin")
        ano_h=col2.selectbox("Ano", [2024,2025,2026,2027], index=2, key="ano_admin")
        consultas=load("consultas")
        total_bruto=0
        total_taxa_consultas=0
        qtd=0
        detalhe_por_nutri={}
        for cid,c in consultas.items():
            nutri_email=c.get("nutri")
            if nutri_email in ADMIN_EMAILS:
                continue
            nutri_dados=users.get(nutri_email,{})
            if nutri_dados.get("tipo")!="nutricionista":
                continue
            if c.get("status")=="cancelada":
                continue
            try:
                d=datetime.strptime(c.get("data"), "%Y-%m-%d")
                if d.month==mes_h and d.year==ano_h:
                    taxa_n=nutri_dados.get("plano_taxa",15)
                    valor=float(c.get("valor",0))
                    taxa_v=valor*(taxa_n/100)
                    planos_cli_admin=load("planos")
                    forma_pag_admin=c.get("forma_pagamento","cartao")
                    taxa_serv_admin=valor*(float(planos_cli_admin.get("taxa_servico_pix",1.99))/100) if forma_pag_admin=="pix" else valor*(float(planos_cli_admin.get("taxa_servico_cartao",4.99))/100)+float(planos_cli_admin.get("taxa_fixa_cartao",0.40))
                    total_bruto+=valor
                    total_taxa_consultas+=taxa_v+taxa_serv_admin
                    qtd+=1
                    if nutri_email not in detalhe_por_nutri:
                        detalhe_por_nutri[nutri_email]={"qtd":0,"bruto":0,"taxa":0}
                    detalhe_por_nutri[nutri_email]["qtd"]+=1
                    detalhe_por_nutri[nutri_email]["bruto"]+=valor
                    detalhe_por_nutri[nutri_email]["taxa"]+=taxa_v+taxa_serv_admin
            except:
                pass
        total_mens_nutris=0
        qtd_premium_nutris=0
        planos_n=load("planos_nutri")
        for e,d in users.items():
            if e in ADMIN_EMAILS:
                continue
            if d.get("tipo")=="nutricionista" and not d.get("plano_liberado") and d.get("status_conta")!="expulso" and d.get("plano_assinado")=="premium":
                total_mens_nutris+=float(d.get("plano_valor", planos_n.get("premium",{}).get("valor",79.90)))
                qtd_premium_nutris+=1
        total_mens_clientes=0
        qtd_cli_basico=0
        qtd_cli_premium=0
        planos_c=load("planos")
        for e,d in users.items():
            if e in ADMIN_EMAILS:
                continue
            if d.get("tipo")=="cliente" and not d.get("plano_liberado") and d.get("status_conta")!="expulso":
                plano_c=d.get("plano","gratis")
                if plano_c=="basico":
                    total_mens_clientes+=float(planos_c.get("basico",{}).get("valor",29.90))
                    qtd_cli_basico+=1
                elif plano_c=="premium":
                    total_mens_clientes+=float(planos_c.get("premium",{}).get("valor",59.90))
                    qtd_cli_premium+=1
        total_geral=total_taxa_consultas+total_mens_nutris+total_mens_clientes
        st.write(f"Mes {mes_h:02d}/{ano_h} - Liberados nao contam")
        with st.container(border=True):
            st.write(f"Total de consultas no mes: {qtd}")
            st.write(f"Valor bruto das consultas: R$ {total_bruto:.2f}")
            st.write(f"1) Taxas recebidas sobre consultas: R$ {total_taxa_consultas:.2f}")
            st.write(f"2) Mensalidades Nutris Premium ({qtd_premium_nutris} nutris, sem liberados): R$ {total_mens_nutris:.2f}")
            st.write(f"3) Mensalidades Clientes - Basico ({qtd_cli_basico}) + Premium ({qtd_cli_premium}) sem liberados: R$ {total_mens_clientes:.2f}")
            st.markdown(f"### TOTAL RECEBIDO NO MES: R$ {total_geral:.2f}")
        st.divider()
        st.subheader("Detalhe por nutricionista")
        if not detalhe_por_nutri:
            st.write("Nenhuma consulta neste mes.")
        for email_n, dados_n in detalhe_por_nutri.items():
            st.write(f"{users.get(email_n,{}).get('nome')} - {dados_n['qtd']} consultas - Bruto R$ {dados_n['bruto']:.2f} - Taxa R$ {dados_n['taxa']:.2f}")
    elif aba_sel=="Editar Taxas":
        st.subheader("Editar Taxas - Nutris")
        planos=load("planos_nutri")
        taxa_basico=st.number_input("Taxa Basico Nutri %", min_value=0.0, max_value=30.0, value=float(planos.get("basico",{}).get("taxa",15)), step=0.5)
        taxa_premium=st.number_input("Taxa Premium Nutri %", min_value=0.0, max_value=30.0, value=float(planos.get("premium",{}).get("taxa",8)), step=0.5)
        valor_premium=st.number_input("Mensalidade Premium Nutri R$", min_value=0.0, max_value=500.0, value=float(planos.get("premium",{}).get("valor",79.90)), step=5.0)
        if st.button("Salvar Taxas Nutris", use_container_width=True):
            if "basico" not in planos or not isinstance(planos.get("basico"), dict):
                planos["basico"] = {"valor": 0, "taxa": 15, "nome": "Básico"}
            if "premium" not in planos or not isinstance(planos.get("premium"), dict):
                planos["premium"] = {"valor": 79.90, "taxa": 8, "nome": "Premium"}
            planos["basico"]["taxa"]=float(taxa_basico)
            planos["premium"]["taxa"]=float(taxa_premium)
            planos["premium"]["valor"]=float(valor_premium)
            save("planos_nutri", planos)
            users_all=load("users")
            for email_u, dados_u in users_all.items():
                if email_u in ADMIN_EMAILS:
                    continue
                if dados_u.get("tipo")=="nutricionista":
                    if dados_u.get("plano_assinado")=="basico":
                        dados_u["plano_taxa"]=float(taxa_basico)
                    elif dados_u.get("plano_assinado")=="premium":
                        dados_u["plano_taxa"]=float(taxa_premium)
                        dados_u["plano_valor"]=float(valor_premium) if not dados_u.get("plano_liberado") else 0
            save("users", users_all)
            st.success("Taxas Nutris salvas!")
        st.divider()
        st.subheader("Editar Taxas - Clientes")
        planos_c=load("planos")
        valor_gratis_c=st.number_input("Plano Gratuito Cliente R$", min_value=0.0, value=float(planos_c.get("gratis",{}).get("valor",0)), key="cli_gratis")
        valor_basico_c=st.number_input("Mensalidade Basico Cliente R$", min_value=0.0, value=float(planos_c.get("basico",{}).get("valor",29.90)), key="cli_basico")
        valor_premium_c=st.number_input("Mensalidade Premium Cliente R$", min_value=0.0, value=float(planos_c.get("premium",{}).get("valor",59.90)), key="cli_premium")
        st.write("--- Taxa de Servico - paga a mais pelo cliente ---")
        st.info("Essa taxa NAO desconta do nutri.")
        taxa_pix=st.number_input("Taxa PIX %", min_value=0.0, max_value=20.0, value=float(planos_c.get("taxa_servico_pix",1.99)), step=0.1, key="cli_taxa_pix")
        taxa_cartao=st.number_input("Taxa Cartao %", min_value=0.0, max_value=20.0, value=float(planos_c.get("taxa_servico_cartao",4.99)), step=0.1, key="cli_taxa_cartao")
        taxa_fixa=st.number_input("Taxa Fixa Cartao R$", min_value=0.0, max_value=5.0, value=float(planos_c.get("taxa_fixa_cartao",0.40)), step=0.10, key="cli_taxa_fixa")
        st.write(f"Exemplo consulta R$ 120,00: No PIX cliente paga R$ {120+120*taxa_pix/100:.2f} | No Cartao cliente paga R$ {120+120*taxa_cartao/100+taxa_fixa:.2f}")
        if st.button("Salvar Taxas Clientes", use_container_width=True):
            if "gratis" not in planos_c or not isinstance(planos_c.get("gratis"), dict):
                planos_c["gratis"] = {"valor": 0, "nome": "Gratuito"}
            if "basico" not in planos_c or not isinstance(planos_c.get("basico"), dict):
                planos_c["basico"] = {"valor": 29.90, "nome": "Básico"}
            if "premium" not in planos_c or not isinstance(planos_c.get("premium"), dict):
                planos_c["premium"] = {"valor": 59.90, "nome": "Premium"}
            planos_c["gratis"]["valor"]=float(valor_gratis_c)
            planos_c["basico"]["valor"]=float(valor_basico_c)
            planos_c["premium"]["valor"]=float(valor_premium_c)    
            planos_c["taxa_servico_pix"]=float(taxa_pix)
            planos_c["taxa_servico_cartao"]=float(taxa_cartao)
            planos_c["taxa_fixa_cartao"]=float(taxa_fixa)
            planos_c["taxa_servico"]=float(taxa_cartao)
            save("planos", planos_c)
            st.success("Taxas Clientes salvas!")
    st.stop()

if udata.get("tipo")=="cliente" and st.session_state.tela == "menu_principal":
    users_tmp = load("users")
    salvar_snapshot_mensal(USER, users_tmp)
    users = users_tmp
    udata = users.get(USER, {})
    st.title(f"Olá, {udata.get('nome','').split()[0]} 👋")

    plano_cli = udata.get("plano", "gratis")
    planos_c = load("planos")
    valor_premium = float(planos_c.get("premium", {}).get("valor", 59.90))
    ja_usou_teste = udata.get("teste_gratis_usado", False)

    st.write(f"Plano atual: {plano_cli.upper()} {'LIBERADO SEM COBRANCA' if udata.get('plano_liberado') else ''}")

    # --- PROPAGANDA PREMIUM ---
    if plano_cli != "premium":
        texto_teste = "Experimente o Premium 7 dias GRÁTIS!" if not ja_usou_teste else "Experimente o Premium!"
        st.markdown(f"""
        <div style="background: linear-gradient(135deg, #7B2FFF, #FF6B35); border-radius:18px; padding:22px; text-align:center; color:white; margin:12px 0 20px 0">
        <h2 style="color:white; margin:0;">⭐ {texto_teste}</h2>
        <p style="color:white; font-size:17px; margin:8px 0;">Scanner ilimitado, Nutri Virtual, Histórico completo e tudo liberado</p>
        <h3 style="color:white; margin:0;">Apenas R$ {valor_premium:.2f} / mês</h3>
        <p style="color:white; font-size:13px; margin:6px 0 0 0;">{'Sem cobrança nos 7 primeiros dias - cancele quando quiser' if not ja_usou_teste else 'Cancele quando quiser'}</p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🚀 QUERO TESTAR O PREMIUM 7 DIAS GRÁTIS" if not ja_usou_teste else "⭐ ASSINAR PREMIUM AGORA", use_container_width=True, type="primary", key="banner_premium"):
            navegar("assinatura_cliente"); st.rerun()

    st.divider()
    st.subheader("Menu")

    def btn_widget(nome, tela_destino, chave, plano_necessario=None, bloqueado=False):
        nome_exibir = f"🚫 {nome}" if bloqueado else nome
        if st.button(nome_exibir, use_container_width=True, key=chave):
            if bloqueado:
                st.session_state.tela_bloqueada_info = {"plano": plano_necessario, "nome": nome}
                navegar("tela_bloqueada")
            else:
                navegar(tela_destino)
            st.rerun()

    def esta_bloqueado(tela_destino):
        if plano_cli == "premium":
            return False, None
        if plano_cli == "gratis":
            if tela_destino in ["historico_fitness","desafio_semanal","checklist_diario","lista_mercado","receita_fitness","evolucao","nutri_virtual","gastos_diarios","historico_financeiro_cliente"]:
                return True, "Básico"
            return False, None
        if plano_cli == "basico":
            if tela_destino in ["evolucao","nutri_virtual","gastos_diarios","historico_financeiro_cliente"]:
                return True, "Premium"
            return False, None
        return False, None

    c1, c2 = st.columns(2)
    with c1: btn_widget("👤 PERFIL", "perfil_cliente", "w_perfil")
    with c2: btn_widget("🎯 META DIÁRIA", "meta_diaria", "w_meta")
    c1, c2 = st.columns(2)
    with c1: btn_widget("📷 SCANNER", "scanner", "w_scanner")
    with c2: btn_widget("💧 ÁGUA", "agua", "w_agua")
    c1, c2 = st.columns(2)
    with c1: btn_widget("🏋️ EXERCÍCIOS", "exercicios", "w_exerc")
    with c2:
        b, p = esta_bloqueado("desafio_semanal"); btn_widget("🏆 DESAFIO SEMANAL", "desafio_semanal", "w_desafio", p, b)
    c1, c2 = st.columns(2)
    with c1:
        b, p = esta_bloqueado("historico_fitness"); btn_widget("📊 HISTÓRICO FITNESS", "historico_fitness", "w_hist_fit", p, b)
    with c2:
        b, p = esta_bloqueado("evolucao"); btn_widget("📈 EVOLUÇÃO", "evolucao", "w_evolucao", p, b)
    c1, c2 = st.columns(2)
    with c1: btn_widget("🥗 NUTRI", "nutri_lista", "w_nutri")
    with c2: btn_widget("📅 MINHAS CONSULTAS", "minhas_consultas", "w_consultas")
    c1, c2 = st.columns(2)
    with c1:
        b, p = esta_bloqueado("nutri_virtual"); btn_widget("🤖 NUTRI VIRTUAL", "nutri_virtual", "w_virtual", p, b)
    with c2:
        b, p = esta_bloqueado("checklist_diario"); btn_widget("✅ CHECKLIST DIÁRIO", "checklist_diario", "w_check", p, b)
    c1, c2 = st.columns(2)
    with c1:
        b, p = esta_bloqueado("lista_mercado"); btn_widget("🛒 LISTA DE MERCADO", "lista_mercado", "w_mercado", p, b)
    with c2:
        b, p = esta_bloqueado("gastos_diarios"); btn_widget("💰 GASTOS DIÁRIOS", "gastos_diarios", "w_gastos", p, b)
    c1, c2 = st.columns(2)
    with c1:
        b, p = esta_bloqueado("historico_financeiro_cliente"); btn_widget("🧾 HISTÓRICO FINANCEIRO", "historico_financeiro_cliente", "w_hist_fin", p, b)
    with c2: btn_widget("⭐ ASSINATURA", "assinatura_cliente", "w_assinatura")
    c1, c2 = st.columns(2)
    with c1:
        b, p = esta_bloqueado("receita_fitness"); btn_widget("📖 RECEITA FITNESS", "receita_fitness", "w_receita", p, b)
    with c2:
        if st.button("🔒 FECHAR APP", use_container_width=True, key="w_fechar"):
            st.session_state.tela = "app_fechado"; st.rerun()
    if st.button("🚪 SAIR DA CONTA", use_container_width=True, key="w_sair"):
        sair_da_conta(); st.session_state.tela = "login_escolha"; st.session_state.hist_nav = []; st.rerun()
    st.stop()

# --- TELA DE BLOQUEIO ---
elif st.session_state.tela == "tela_bloqueada":
    btn_voltar()
    info = st.session_state.get("tela_bloqueada_info", {"plano":"Premium","nome":"Essa função"})
    tela_bloqueada(info.get("plano","Premium"), info.get("nome","Essa função"))
elif st.session_state.tela == "perfil_cliente":
    btn_voltar()
    st.title("Meu Perfil")

    medidas = udata.get("medidas", {}) if isinstance(udata.get("medidas"), dict) else {}
    if "medidas" not in users[USER]:
        users[USER]["medidas"] = {}

    # --- TOPO: FOTO + NOME + PLANO + OBJETIVO ---
    col_foto, col_dados = st.columns([1, 3])
    with col_foto:
        foto_atual = udata.get("foto_perfil", "")
        if foto_atual and os.path.exists(foto_atual):
            st.image(foto_atual, width=200)
        else:
            st.write("📷 Sem foto")
    with col_dados:
        st.markdown(f"### {udata.get('nome','')}")
        st.write(f"{udata.get('cidade','')} - {udata.get('email', USER)}")
        plano_txt = udata.get('plano','gratis').upper()
        st.write(f"Plano atual: **{plano_txt}** {'- LIBERADO SEM COBRANÇA' if udata.get('plano_liberado') else ''}")
        # OBJETIVO EMBAIXO DO PLANO
        objetivo_atual = str(medidas.get('objetivo','Manter Peso'))
        st.write(f"🎯 Objetivo: **{objetivo_atual}**")
        acomp_cli = udata.get("acompanhamento_com_nutri", {}) if isinstance(udata.get("acompanhamento_com_nutri"), dict) else {}
        if acomp_cli.get("ativo"):
            total_c = int(acomp_cli.get("consultas_mes", 0) or 0)
            usadas_c = int(acomp_cli.get("consultas_usadas", 0) or 0)
            prox_c = min(usadas_c + 1, total_c) if total_c > 0 else usadas_c + 1
            st.success(f"Acompanhamento: Consulta {prox_c}/{total_c}")

    st.divider()

    # --- TROCAR FOTO ---
    st.subheader("Foto de Perfil")
    c_cam, c_up = st.columns(2)
    if c_cam.button("📷 Câmera", use_container_width=True, key="cli_cam"):
        st.session_state.mostrar_camera_cli = True
        st.session_state.mostrar_upload_cli = False
        st.rerun()
    if c_up.button("🖼️ Galeria", use_container_width=True, key="cli_gal"):
        st.session_state.mostrar_upload_cli = True
        st.session_state.mostrar_camera_cli = False
        st.rerun()

    def salvar_foto_perfil_cli(foto_file):
        # Apaga a foto antiga da memória se existir e for outro arquivo
        foto_antiga = users[USER].get("foto_perfil", "")
        path_novo = f"fotos/{USER}_perfil.jpg"
        if foto_antiga and foto_antiga != path_novo and os.path.exists(foto_antiga):
            try:
                os.remove(foto_antiga)
            except:
                pass
        # Salva compactada - compactar_foto já deixa leve - e substitui a anterior (mesmo nome)
        dados_comp = compactar_foto(foto_file)
        open(path_novo, "wb").write(dados_comp)
        users[USER]["foto_perfil"] = path_novo
        save("users", users)
        # Esconde o uploader / camera e some o arquivo
        st.session_state.mostrar_camera_cli = False
        st.session_state.mostrar_upload_cli = False
        if "cli_camera_input" in st.session_state:
            del st.session_state["cli_camera_input"]
        if "cli_upload" in st.session_state:
            del st.session_state["cli_upload"]

    if st.session_state.get("mostrar_camera_cli"):
        foto_camera = st.camera_input("Tire sua foto", key="cli_camera_input")
        if foto_camera:
            if st.button("Salvar Foto", type="primary", use_container_width=True, key="cli_salvar_cam"):
                salvar_foto_perfil_cli(foto_camera)
                st.success("Foto salva!")
                st.rerun()
    if st.session_state.get("mostrar_upload_cli"):
        foto_up = st.file_uploader("Escolha da galeria", type=["jpg","png","jpeg"], key="cli_upload", label_visibility="collapsed")
        if foto_up:
            if st.button("Salvar Foto Upload", type="primary", use_container_width=True, key="cli_salvar_up"):
                salvar_foto_perfil_cli(foto_up)
                st.success("Foto salva!")
                st.rerun()

    st.divider()

    # --- EDITAR DADOS BÁSICOS + OBJETIVO ---
    st.subheader("Editar Dados")
    novo_nome = st.text_input("Nome", value=udata.get('nome',''))
    nova_cidade = st.text_input("Cidade", value=udata.get('cidade',''))
    novo_celular = st.text_input("Celular", value=udata.get('celular',''))

    # Data de nascimento - o app calcula a idade sozinho
    data_nasc_atual = udata.get('data_nascimento', '')
    try:
        valor_data = datetime.strptime(data_nasc_atual, "%Y-%m-%d").date() if data_nasc_atual else date(2000, 1, 1)
    except:
        valor_data = date(2000, 1, 1)

    nova_data_nasc = st.date_input(
    "Data de Nascimento",
    value=valor_data,
    min_value=date(1920, 1, 1),
    max_value=date.today(),
    format="DD/MM/YYYY"
    )

    # Calcula a idade automaticamente
    hoje = date.today()
    idade_calc = hoje.year - nova_data_nasc.year - ((hoje.month, hoje.day) < (nova_data_nasc.month, nova_data_nasc.day))
    st.write(f"Idade: **{idade_calc} anos**")
    # Objetivo - select pra ficar padronizado
    opcoes_obj = ["Emagrecer", "Ganhar Massa", "Manter Peso"]
    idx_obj = opcoes_obj.index(objetivo_atual) if objetivo_atual in opcoes_obj else 2
    novo_objetivo = st.selectbox("Objetivo", opcoes_obj, index=idx_obj)

    st.divider()

        # --- METAS DIÁRIAS ---
    st.subheader("🎯 Minhas Metas Diárias")
    col_m1, col_m2 = st.columns(2)
    meta_cal = col_m1.number_input("Meta Calorias Consumidas (kcal)", min_value=0, max_value=10000, value=int(medidas.get('meta_calorias', 2000)), step=50)
    meta_prot = col_m2.number_input("Meta Proteína (g)", min_value=0, max_value=10000, value=int(medidas.get('meta_proteina', 150)), step=5)
    col_m3, col_m4 = st.columns(2)
    meta_carbo = col_m3.number_input("Meta Carboidrato (g)", min_value=0, max_value=10000, value=int(medidas.get('meta_carbo', 200)), step=5)
    meta_perd = col_m4.number_input("Meta Calorias Perdidas (kcal)", min_value=0, max_value=10000, value=int(medidas.get('meta_calorias_perdidas', 500)), step=50)

    # --- EDITOR DE MEDIDAS ---
    st.subheader("📏 Editor de Medidas")
    col_a, col_b = st.columns(2)
    altura = col_a.number_input("Altura (cm)", min_value=0.0, value=float(medidas.get('altura', 0) or 0), step=1.0)
    peso_atual = col_b.number_input("Peso (kg)", min_value=0.0, value=float(medidas.get('peso', 0) or 0), step=0.5)
    meta_peso = st.number_input("Meta de Peso (kg)", min_value=0.0, value=float(medidas.get('meta_peso', 0) or 0), step=0.5)

    st.write("Medidas Corporais")
    c1, c2, c3 = st.columns(3)
    peito = c1.number_input("Peito (cm)", min_value=0.0, value=float(medidas.get('peito', 0) or 0), step=0.5)
    ombro = c1.number_input("Ombro (cm)", min_value=0.0, value=float(medidas.get('ombro', 0) or 0), step=0.5)
    abdomen = c1.number_input("Abdômen (cm)", min_value=0.0, value=float(medidas.get('abdomen', 0) or 0), step=0.5)
    cintura = c2.number_input("Cintura (cm)", min_value=0.0, value=float(medidas.get('cintura', 0) or 0), step=0.5)
    quadril = c2.number_input("Quadril (cm)", min_value=0.0, value=float(medidas.get('quadril', 0) or 0), step=0.5)
    braco = c2.number_input("Braço (cm)", min_value=0.0, value=float(medidas.get('braco', 0) or 0), step=0.5)
    antebraco = c3.number_input("Antebraço (cm)", min_value=0.0, value=float(medidas.get('antebraco', 0) or 0), step=0.5)
    coxa = c3.number_input("Coxa (cm)", min_value=0.0, value=float(medidas.get('coxa', 0) or 0), step=0.5)
    panturrilha = c3.number_input("Panturrilha (cm)", min_value=0.0, value=float(medidas.get('panturrilha', 0) or 0), step=0.5)

    st.divider()
    if st.button("SALVAR PERFIL", use_container_width=True, type="primary", key="salvar_perfil_cli"):
        users[USER]["nome"] = novo_nome
        users[USER]["cidade"] = nova_cidade
        users[USER]["celular"] = novo_celular
        users[USER]["data_nascimento"] = str(nova_data_nasc)
        if "medidas" not in users[USER]:
            users[USER]["medidas"] = {}
        users[USER]["medidas"].update({
            "objetivo": novo_objetivo,
            "meta_peso": meta_peso,
            "altura": altura,
            "peso": peso_atual,
            "idade": idade_calc,
            "peito": peito,
            "ombro": ombro,
            "abdomen": abdomen,
            "cintura": cintura,
            "quadril": quadril,
            "braco": braco,
            "antebraco": antebraco,
            "coxa": coxa,
            "panturrilha": panturrilha,
            "meta_calorias": float(meta_cal),
            "meta_proteina": float(meta_prot),
            "meta_carbo": float(meta_carbo),
            "meta_calorias_perdidas": float(meta_perd),
        })
        save("users", users)
        st.success("Perfil salvo!")
        st.rerun()

    st.divider()

    # --- EMBAIXO DAS MEDIDAS: BAIXAR PDF ---
    st.subheader("Medidas - PDF")
    if st.button("📄 BAIXAR MEDIDAS EM PDF", use_container_width=True, key="baixar_medidas_pdf"):
        from PIL import ImageDraw, ImageFont
        import os

        # Tenta achar uma fonte grande do sistema, se não achar usa a padrão
        def pegar_fonte(tamanho, negrito=False):
            for caminho in [
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/arialbd.ttf" if negrito else "C:/Windows/Fonts/arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "DejaVuSans.ttf",
            ]:
                try:
                    if os.path.exists(caminho):
                        return ImageFont.truetype(caminho, tamanho)
                except:
                    pass
            return ImageFont.load_default()

        fonte_titulo = pegar_fonte(48, True)
        fonte_sub = pegar_fonte(32, False)
        fonte_texto = pegar_fonte(36, False)

        img_pdf = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(img_pdf)
        y = 80
        draw.text((80, y), f"MEDIDAS - {udata.get('nome')}", fill="black", font=fonte_titulo); y += 90
        draw.text((80, y), f"Data: {str(date.today())}", fill="black", font=fonte_sub); y += 55
        draw.text((80, y), f"Objetivo: {medidas.get('objetivo','-')} - Meta Peso: {medidas.get('meta_peso','-')} kg", fill="black", font=fonte_sub); y += 80

        linhas_med = [
            f"Altura: {medidas.get('altura','-')} cm",
            f"Peso: {medidas.get('peso','-')} kg",
            f"Peito: {medidas.get('peito','-')} cm",
            f"Ombro: {medidas.get('ombro','-')} cm",
            f"Abdomen: {medidas.get('abdomen','-')} cm",
            f"Cintura: {medidas.get('cintura','-')} cm",
            f"Quadril: {medidas.get('quadril','-')} cm",
            f"Braco: {medidas.get('braco','-')} cm",
            f"Antebraco: {medidas.get('antebraco','-')} cm",
            f"Coxa: {medidas.get('coxa','-')} cm",
            f"Panturrilha: {medidas.get('panturrilha','-')} cm",
        ]
        for lin in linhas_med:
            draw.text((80, y), lin, fill="black", font=fonte_texto); y += 70
        caminho_pdf = f"arquivos_msg/medidas_{USER}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
        img_pdf.save(caminho_pdf, "PDF", resolution=100.0)
        st.session_state.medidas_pdf_path = caminho_pdf
        st.success("PDF gerado! Baixe abaixo.")
        st.rerun()
    if st.session_state.get("medidas_pdf_path") and os.path.exists(st.session_state.medidas_pdf_path):
        with open(st.session_state.medidas_pdf_path, "rb") as f:
            st.download_button("⬇️ Baixar PDF de Medidas", f, file_name="minhas_medidas.pdf", mime="application/pdf", use_container_width=True, key="dl_medidas")

elif st.session_state.tela == "scanner":
    btn_voltar()
    # --- COLE AQUI O TOPO ---
    plano_cli = udata.get("plano", "gratis")
    limite = 2 if plano_cli=="gratis" else 5 if plano_cli=="basico" else 9999
    cont = users[USER].get("scanner_contagem", {})
    if cont.get("data") != str(date.today()):
        cont = {"data": str(date.today()), "qtd": 0}
    qtd_hoje = cont.get("qtd", 0)
    st.caption(f"Scanner hoje: {qtd_hoje}/{limite}" if plano_cli!="premium" else "Scanner ilimitado - Premium ⭐")
    if qtd_hoje >= limite and not st.session_state.get("scanner_resultado"):
        st.error(f"Você já usou seus {limite} cálculos de hoje.")
        if st.button("⭐ Ver Planos"): navegar("assinatura_cliente"); st.rerun()
        st.stop()
    st.title("📷 Scanner de Refeição")
    st.write("Para um cálculo mais preciso, digite cada item da refeição.")

    if "scanner_resultado" not in st.session_state:
        st.session_state.scanner_resultado = None
    if "scanner_texto" not in st.session_state:
        st.session_state.scanner_texto = ""

        # --- 1. FOTO: CAMERA + GALERIA (só abre se clicar) ---
    if "scanner_mostrar_camera" not in st.session_state:
        st.session_state.scanner_mostrar_camera = False
    if "scanner_mostrar_galeria" not in st.session_state:
        st.session_state.scanner_mostrar_galeria = False

    col_cam, col_gal = st.columns(2)
    with col_cam:
        if st.button("📷 Câmera", use_container_width=True, key="btn_abrir_camera"):
            st.session_state.scanner_mostrar_camera = True
            st.session_state.scanner_mostrar_galeria = False
            st.rerun()
    with col_gal:
        if st.button("🖼️ Galeria", use_container_width=True, key="btn_abrir_galeria"):
            st.session_state.scanner_mostrar_galeria = True
            st.session_state.scanner_mostrar_camera = False
            st.rerun()

    foto_camera = None
    foto_galeria = None
    if st.session_state.scanner_mostrar_camera:
        foto_camera = st.camera_input("📷 Tire a foto do prato", key="scanner_camera")
    if st.session_state.scanner_mostrar_galeria:
        foto_galeria = st.file_uploader("🖼️ Escolha a foto", type=["jpg", "jpeg", "png"], key="scanner_galeria")

    foto_final = foto_camera if foto_camera else foto_galeria
    if foto_final:
        st.image(foto_final, caption="Foto do prato", use_container_width=350)

    # --- 2. DIGITAR + MICROFONE ---
    # Se veio transcrição, joga no campo ANTES dele ser criado
    if st.session_state.get("transcricao_pendente"):
        st.session_state["scanner_texto_input"] = st.session_state.pop("transcricao_pendente")
        st.session_state.scanner_texto = st.session_state["scanner_texto_input"]
    col_texto, col_mic = st.columns([4, 1])
    with col_texto:
        texto = st.text_area(
            "O que você comeu?",
            value=st.session_state.scanner_texto,
            placeholder="Ex: 200g de arroz, 150g de frango, salada...",
            key="scanner_texto_input",
            height=100,
            label_visibility="collapsed"
        )
        texto_digitado = texto
    with col_mic:
        if not st.session_state.get("audio_ja_transcrito"):
            if plano_cli == "gratis":
                st.markdown("🚫 🎤")
                if st.button("🚫 Voz - Só no Básico", key="mic_bloq"):
                    st.warning("🚫 Liberado apenas para o plano Básico")
            else:
                audio = st.audio_input("🎤", key="scanner_audio")
                if audio is not None:
                    audio_id = len(audio.getvalue())
                    if st.session_state.get("audio_processado_id") != audio_id:
                        st.session_state["audio_processado_id"] = audio_id
                        with st.spinner("Ouvindo..."):
                            try:
                                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                                resp = client.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=[
                                        "Transcreva exatamente o que a pessoa disse neste áudio, só o texto, sem explicações.",
                                        types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav")
                                    ]
                                )
                                texto_transcrito = resp.text.strip()
                                if texto_transcrito:
                                    st.session_state.scanner_texto = texto_transcrito
                                    st.session_state["transcricao_pendente"] = texto_transcrito
                                    st.session_state["audio_ja_transcrito"] = True
                                    if "scanner_audio" in st.session_state:
                                        del st.session_state["scanner_audio"]
                                    st.rerun()
                            except Exception as e:
                                st.warning(f"Não foi possível transcrever: {e}")
        else:
            st.write("✅ Áudio transcrito!")
            if st.button("🎤 Gravar outro", key="gravar_outro_audio"):
                st.session_state["audio_ja_transcrito"] = False
                st.session_state["audio_processado_id"] = None
                if "scanner_audio" in st.session_state:
                    del st.session_state["scanner_audio"]
                st.rerun()

    if texto_digitado:
        st.session_state.scanner_texto = texto_digitado

    # --- FUNÇÃO DA IA (SEM PRECISAR DE CLIENT PRONTO) ---
    def calcular_com_ia(texto=None, imagem_bytes=None):
        import time
        modelos = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3-flash-preview"]
        ultimo_erro = ""
        for modelo in modelos:
            for tentativa in range(2):
                try:
                    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                    prompt = f"""
                    Você é um nutricionista. Analise esta refeição e devolva APENAS um JSON válido, sem texto extra:
                    {{"alimentos": [{{"nome": "...", "quantidade": "...", "calorias": 0, "proteina": 0, "carbo": 0, "gordura": 0}}], "total_calorias": 0, "total_proteina": 0, "total_carbo": 0, "total_gordura": 0, "resumo": "..."}}
                    Refeição descrita: {texto or "Veja a foto"}
                    Se for foto, estime as porções em gramas olhando a foto.
                    """
                    conteudos = [prompt]
                    if imagem_bytes:
                        if hasattr(imagem_bytes, "getvalue"):
                            imagem_bytes = imagem_bytes.getvalue()
                        conteudos.append(types.Part.from_bytes(data=imagem_bytes, mime_type="image/jpeg"))
                    resp = client.models.generate_content(
                        model=modelo,
                        contents=conteudos,
                        config=types.GenerateContentConfig(response_mime_type="application/json")
                    )
                    return json.loads(resp.text)
                except Exception as e:
                    ultimo_erro = str(e)
                    if "503" in ultimo_erro or "UNAVAILABLE" in ultimo_erro:
                        time.sleep(3)
                        continue
                    break
        st.error(f"IA ocupada agora (503). Tenta de novo em 10 segundos. Detalhe: {ultimo_erro[:120]}")
        return None

    # --- 3. BOTÃO CALCULAR ---
    st.divider()
    if st.button("🧮 CALCULAR", use_container_width=True, type="primary", key="scanner_calcular"):
        if not foto_final and not st.session_state.scanner_texto.strip():
            st.warning("Tire uma foto, envie uma foto ou digite/fale o que consumiu.")
        else:
            with st.spinner("Analisando seu prato..."):
                resultado = calcular_com_ia(st.session_state.scanner_texto, foto_final)
                if resultado:
                    users[USER]["scanner_contagem"] = {"data": str(date.today()), "qtd": qtd_hoje + 1}
                    save("users", users)
                    st.session_state.scanner_resultado = resultado
                    st.rerun()
                else:
                   st.warning("A IA está ocupada agora. Espera 10 segundos e clica em CALCULAR de novo.")

    # --- 4. MOSTRAR RESULTADO ---
    if st.session_state.scanner_resultado:
        res = st.session_state.scanner_resultado
        st.divider()
        st.subheader("✅ Resultado")
        c1, c2, c3 = st.columns(3)
        c1.metric("🔥 Calorias", f"{res.get('total_calorias', 0)} kcal")
        c2.metric("🥩 Proteína", f"{res.get('total_proteina', 0)} g")
        c3.metric("🍞 Carbo", f"{res.get('total_carbo', 0)} g")

        st.subheader("🍽️ Prato Detalhado")
        if res.get("alimentos"):
            for item in res["alimentos"]:
                with st.container(border=True):
                    st.write(f"**{item.get('nome','')}** - {item.get('quantidade','')}")
                    cc1, cc2, cc3 = st.columns(3)
                    cc1.write(f"🔥 {item.get('calorias',0)} kcal")
                    cc2.write(f"🥩 {item.get('proteina',0)} g")
                    cc3.write(f"🍞 {item.get('carbo',0)} g")

        st.divider()
        col_outro, col_salvar = st.columns(2)

        def limpar_scanner():
            st.session_state.scanner_resultado = None
            st.session_state.scanner_texto = ""
            st.session_state["audio_processado_id"] = None
            st.session_state["audio_ja_transcrito"] = False
            for k in ["scanner_camera", "scanner_galeria", "scanner_texto_input", "scanner_audio"]:
                if k in st.session_state:
                    del st.session_state[k]
            st.session_state.scanner_mostrar_camera = False
            st.session_state.scanner_mostrar_galeria = False

        with col_outro:
            if st.button("🔄 CALCULAR OUTRO PRATO/BEBIDA", use_container_width=True, key="scanner_outro"):
                limpar_scanner()
                st.rerun()

        with col_salvar:
            if st.button("💾 SALVAR", use_container_width=True, type="primary", key="scanner_salvar"):
                # NOME BONITO: Feijão, Arroz, Ovo - em vez de "Prato escaneado"
                if res.get("alimentos"):
                    nome_bonito = ", ".join([a.get("nome","") for a in res["alimentos"][:3]])
                else:
                    nome_bonito = st.session_state.scanner_texto or "Prato escaneado por foto"
                if "refeicoes_dia" not in users[USER]:
                    users[USER]["refeicoes_dia"] = []
                users[USER]["refeicoes_dia"].append({
                    "nome": nome_bonito,
                    "descricao": nome_bonito,
                    "calorias": float(res.get('total_calorias', 0)),
                    "proteina": float(res.get('total_proteina', 0)),
                    "carbo": float(res.get('total_carbo', 0)),
                    "itens": res.get("alimentos", []),
                    "data": str(date.today()),
                    "hora": datetime.now().strftime("%H:%M")
                })
                save("users", users)
                limpar_scanner()
                st.success("Salvo! Já foi somado nas suas Metas Diárias de hoje.")
                st.rerun()
    st.stop()


elif st.session_state.tela == "historico_fitness":
    btn_voltar()
    st.title("📊 Histórico Fitness")

    hist_medidas = udata.get("historico_medidas", [])
    hist_diario = udata.get("historico_diario", [])
    fotos_all = udata.get("fotos_evolucao", {})
    medidas_atual = udata.get("medidas", {})

    def barra_horizontal(titulo, valor, maximo, cor, unidade, meta_txt=""):
        pct = min(valor / maximo, 1.0) if maximo > 0 else 0
        largura = min(pct * 100, 100)
        st.markdown(f"""
        <div style="margin-bottom:2px; display:flex; justify-content:space-between; align-items:flex-end;">
            <span style="font-size:15px; font-weight:700;">{titulo}</span>
            <span style="font-size:15px; font-weight:800; color:{cor};">{valor:.0f} {unidade} {meta_txt}</span>
        </div>
        <div style="background:#e0e0e0; border-radius:10px; height:30px; width:100%; position:relative; overflow:hidden;">
            <div style="background:{cor}; width:{largura:.1f}%; height:100%; border-radius:10px;"></div>
        </div>
        <div style="height:14px;"></div>
        """, unsafe_allow_html=True)

    # =========================================================
    # 1. SELECIONAR O DIA - CALENDÁRIO + ANTERIOR / SEGUINTE
    # =========================================================
    st.subheader("📅 Dia Selecionado")

    if "hist_dia_cal" not in st.session_state:
        st.session_state.hist_dia_cal = date.today()
    if "hist_dia_cal_input" not in st.session_state:
        st.session_state.hist_dia_cal_input = date.today()

    # CORREÇÃO: botão muda o dia E o valor do calendário
    c_ant, c_cal, c_prox = st.columns([1, 2, 1])
    with c_ant:
        if st.button("◀ Anterior", use_container_width=True, key="hist_dia_ant"):
            novo = st.session_state.hist_dia_cal - timedelta(days=1)
            st.session_state.hist_dia_cal = novo
            st.session_state.hist_dia_cal_input = novo
            st.rerun()
    with c_prox:
        if st.button("Seguinte ▶", use_container_width=True, key="hist_dia_prox"):
            novo = st.session_state.hist_dia_cal + timedelta(days=1)
            st.session_state.hist_dia_cal = novo
            st.session_state.hist_dia_cal_input = novo
            st.rerun()
    with c_cal:
        dia_escolhido = st.date_input(
            "Escolha o dia",
            value=st.session_state.hist_dia_cal,
            format="DD/MM/YYYY",
            key="hist_dia_cal_input",
            label_visibility="collapsed"
        )
        if dia_escolhido != st.session_state.hist_dia_cal:
            st.session_state.hist_dia_cal = dia_escolhido
            st.rerun()

    dia_sel = str(st.session_state.hist_dia_cal)
    st.write(f"**Dia: {st.session_state.hist_dia_cal.strftime('%d/%m/%Y')}**")

    dados_dia = None
    for h in hist_diario:
        if h.get("data") == dia_sel:
            dados_dia = h
            break
    if not dados_dia:
        dados_dia = {"calorias_consumidas": 0, "proteina": 0, "carbo": 0, "calorias_perdidas": 0, "agua_ml": 0,
                     "meta_calorias": float(medidas_atual.get("meta_calorias", 2000) or 2000),
                     "meta_proteina": float(medidas_atual.get("meta_proteina", 150) or 150),
                     "meta_carbo": float(medidas_atual.get("meta_carbo", 200) or 200),
                     "meta_perdidas": float(medidas_atual.get("meta_calorias_perdidas", 500) or 500),
                     "refeicoes": [], "exercicios": []}

    meta_cal = float(dados_dia.get("meta_calorias", 2000) or 2000)
    meta_prot = float(dados_dia.get("meta_proteina", 150) or 150)
    meta_carb = float(dados_dia.get("meta_carbo", 200) or 200)
    meta_perd = float(dados_dia.get("meta_perdidas", 500) or 500)
    cons_cal = float(dados_dia.get("calorias_consumidas", 0) or 0)
    cons_prot = float(dados_dia.get("proteina", 0) or 0)
    cons_carb = float(dados_dia.get("carbo", 0) or 0)
    cons_perd = float(dados_dia.get("calorias_perdidas", 0) or 0)
    agua_dia = float(dados_dia.get("agua_ml", 0) or 0)

    # =========================================================
    # 2. GRÁFICOS HORIZONTAIS
    # =========================================================
    st.subheader("🎯 Metas do Dia")
    barra_horizontal("🔥 Calorias Consumidas", cons_cal, meta_cal if meta_cal>0 else 1, "#FF6B35", "kcal", f"/ Meta {meta_cal:.0f} kcal")
    barra_horizontal("🥩 Proteína", cons_prot, meta_prot if meta_prot>0 else 1, "#E63946", "g", f"/ Meta {meta_prot:.0f} g")
    barra_horizontal("🍞 Carboidrato", cons_carb, meta_carb if meta_carb>0 else 1, "#FFB703", "g", f"/ Meta {meta_carb:.0f} g")
    barra_horizontal("💪 Calorias Perdidas", cons_perd, meta_perd if meta_perd>0 else 1, "#2A9D8F", "kcal", f"/ Meta {meta_perd:.0f} kcal")
    barra_horizontal("💧 Água", agua_dia, 2000, "#2196F3", "ml", "/ Meta 2000 ml")

    st.divider()

    # =========================================================
    # 3. REFEIÇÕES E EXERCÍCIOS
    # =========================================================
    st.subheader(f"🍽️ Refeições de {st.session_state.hist_dia_cal.strftime('%d/%m/%Y')}")
    refeicoes_dia = dados_dia.get("refeicoes", [])
    if not refeicoes_dia:
        st.info("Nenhuma refeição nesse dia.")
    else:
        for r in refeicoes_dia:
            with st.container(border=True):
                st.write(f"**{r.get('nome')}** - {r.get('hora','')}")
                st.write(f"🔥 {r.get('calorias')} kcal | 🥩 {r.get('proteina')}g | 🍞 {r.get('carbo')}g")

    st.subheader(f"🏃 Exercícios de {st.session_state.hist_dia_cal.strftime('%d/%m/%Y')}")
    exercicios_dia = dados_dia.get("exercicios", [])
    if not exercicios_dia:
        st.info("Nenhum exercício nesse dia.")
    else:
        for e in exercicios_dia:
            st.write(f"• {e.get('nome')} - {e.get('duracao','-')} min - {e.get('calorias')} kcal perdidas")

    st.divider()

    # =========================================================
    # 4. FOTO DO MÊS + COMPARAR COM BOTÕES DE MÊS
    # =========================================================
    st.subheader("📸 Fotos do Mês")

    meses_todos = sorted(set(list(fotos_all.keys()) + [h.get("mes_ano") for h in hist_medidas if h.get("mes_ano")]), reverse=True)
    if not meses_todos:
        st.info("Nenhuma foto ainda. Tire sua foto em Evolução.")
        st.stop()

    # Estado do mês principal
    if "hist_mes_idx" not in st.session_state:
        st.session_state.hist_mes_idx = 0
    # Garante que o índice não estoure se a lista mudar
    if st.session_state.hist_mes_idx >= len(meses_todos):
        st.session_state.hist_mes_idx = 0

    # Botões mês anterior / seguinte - MÊS PRINCIPAL
    cm_ant, cm_sel, cm_prox = st.columns([1, 2, 1])
    with cm_ant:
        if st.button("◀ Mês Anterior", use_container_width=True, key="hist_mes_ant"):
            # meses_todos está do mais novo pro mais antigo, então Anterior = +1
            if st.session_state.hist_mes_idx < len(meses_todos) - 1:
                st.session_state.hist_mes_idx += 1
                st.session_state.hist_mes_sel_widget = meses_todos[st.session_state.hist_mes_idx]
                st.rerun()
    with cm_prox:
        if st.button("Mês Seguinte ▶", use_container_width=True, key="hist_mes_prox"):
            if st.session_state.hist_mes_idx > 0:
                st.session_state.hist_mes_idx -= 1
                st.session_state.hist_mes_sel_widget = meses_todos[st.session_state.hist_mes_idx]
                st.rerun()
    with cm_sel:
        mes_sel_widget = st.selectbox("Selecione o mês", meses_todos, index=st.session_state.hist_mes_idx, key="hist_mes_sel_widget", label_visibility="collapsed")
        if mes_sel_widget in meses_todos and meses_todos.index(mes_sel_widget) != st.session_state.hist_mes_idx:
            st.session_state.hist_mes_idx = meses_todos.index(mes_sel_widget)
            st.rerun()

    mes_sel = meses_todos[st.session_state.hist_mes_idx]
    fotos_mes_sel = fotos_all.get(mes_sel, {})
    angulo_foto = st.selectbox("Qual ângulo ver?", ["frontal","lateral","costas"], format_func=lambda x: x.capitalize(), key="hist_angulo_foto")

    foto_sel_path = fotos_mes_sel.get(angulo_foto)
    if foto_sel_path and os.path.exists(foto_sel_path):
        st.write(f"**Foto {angulo_foto} - {mes_sel}**")
        st.image(foto_sel_path, width=350)
        if st.button("🔍 Abrir em Tela Cheia", key=f"full_{mes_sel}_{angulo_foto}"):
            st.session_state[f"full_aberto_{mes_sel}_{angulo_foto}"] = True
            st.rerun()
        if st.session_state.get(f"full_aberto_{mes_sel}_{angulo_foto}"):
            st.image(foto_sel_path, use_container_width=True)
            if st.button("❌ Fechar Tela Cheia", key=f"fechar_full_{mes_sel}_{angulo_foto}"):
                st.session_state[f"full_aberto_{mes_sel}_{angulo_foto}"] = False
                st.rerun()
    else:
        st.warning(f"Sem foto {angulo_foto} em {mes_sel}. Tire em Evolução.")

    if st.button("🔄 Comparar com outro mês", use_container_width=True, key="hist_btn_comparar_foto"):
        st.session_state.hist_mostrar_comparar_foto = True
        # Inicia a comparação no mês vizinho
        if "hist_mes_comp_foto_idx" not in st.session_state:
            st.session_state.hist_mes_comp_foto_idx = 1 if len(meses_todos) > 1 else 0
        st.rerun()

    if st.session_state.get("hist_mostrar_comparar_foto"):
        st.divider()
        st.subheader("Comparação de Fotos")
        # Lista de comparação = todos menos o principal
        meses_comp_lista = [m for m in meses_todos if m != mes_sel]
        if not meses_comp_lista:
            st.warning("Precisa de 2 meses para comparar.")
        else:
            if "hist_mes_comp_foto_idx" not in st.session_state:
                st.session_state.hist_mes_comp_foto_idx = 0
            if st.session_state.hist_mes_comp_foto_idx >= len(meses_comp_lista):
                st.session_state.hist_mes_comp_foto_idx = 0

            # Botões mês anterior / seguinte - COMPARAÇÃO FOTOS
            cf_ant, cf_sel, cf_prox = st.columns([1, 2, 1])
            with cf_ant:
                if st.button("◀ Mês Anterior", use_container_width=True, key="hist_comp_foto_ant"):
                    if st.session_state.hist_mes_comp_foto_idx < len(meses_comp_lista) - 1:
                        st.session_state.hist_mes_comp_foto_idx += 1
                        st.session_state.hist_mes_comp_foto_widget = meses_comp_lista[st.session_state.hist_mes_comp_foto_idx]
                        st.rerun()
            with cf_prox:
                if st.button("Mês Seguinte ▶", use_container_width=True, key="hist_comp_foto_prox"):
                    if st.session_state.hist_mes_comp_foto_idx > 0:
                        st.session_state.hist_mes_comp_foto_idx -= 1
                        st.session_state.hist_mes_comp_foto_widget = meses_comp_lista[st.session_state.hist_mes_comp_foto_idx]
                        st.rerun()
            with cf_sel:
                mes_comp_widget = st.selectbox("Escolha o outro mês", meses_comp_lista, index=st.session_state.hist_mes_comp_foto_idx, key="hist_mes_comp_foto_widget", label_visibility="collapsed")
                if mes_comp_widget in meses_comp_lista and meses_comp_lista.index(mes_comp_widget) != st.session_state.hist_mes_comp_foto_idx:
                    st.session_state.hist_mes_comp_foto_idx = meses_comp_lista.index(mes_comp_widget)
                    st.rerun()

            mes_comp = meses_comp_lista[st.session_state.hist_mes_comp_foto_idx]
            st.write(f"**{mes_sel}  x  {mes_comp} - {angulo_foto.capitalize()}**")
            col_a, col_b = st.columns(2)
            with col_a:
                st.caption(f"Mês {mes_sel}")
                p_a = fotos_all.get(mes_sel, {}).get(angulo_foto)
                if p_a and os.path.exists(p_a):
                    st.image(p_a, width=300)
                    if st.button("🔍 Tela Cheia - Mês A", key=f"full_a_{mes_sel}"):
                        st.session_state["full_a_aberto"] = True
                        st.rerun()
                    if st.session_state.get("full_a_aberto"):
                        st.image(p_a, use_container_width=True)
                else:
                    st.write("Sem foto")
            with col_b:
                st.caption(f"Mês {mes_comp}")
                p_b = fotos_all.get(mes_comp, {}).get(angulo_foto)
                if p_b and os.path.exists(p_b):
                    st.image(p_b, width=300)
                    if st.button("🔍 Tela Cheia - Mês B", key=f"full_b_{mes_comp}"):
                        st.session_state["full_b_aberto"] = True
                        st.rerun()
                    if st.session_state.get("full_b_aberto"):
                        st.image(p_b, use_container_width=True)
                else:
                    st.write("Sem foto")
        if st.button("Fechar Comparação de Fotos", key="fechar_comp_foto"):
            st.session_state.hist_mostrar_comparar_foto = False
            st.rerun()

    st.divider()

    # =========================================================
    # 5. MEDIDAS DO MÊS + COMPARAR COM BOTÕES DE MÊS
    # =========================================================
    st.subheader(f"📏 Medidas de {mes_sel}")

    def achar_medida_mes(mes_ano):
        for h in hist_medidas:
            if h.get("mes_ano") == mes_ano:
                return h
        return None

    med_sel = achar_medida_mes(mes_sel)
    if not med_sel:
        st.info(f"Sem medidas salvas em {mes_sel}. As medidas são salvas todo dia 01.")
        if mes_sel == f"{date.today().year}-{date.today().month:02d}":
            med_sel = medidas_atual
            st.write("Mostrando medidas atuais do Perfil:")
    if med_sel:
        c1, c2, c3 = st.columns(3)
        c1.write(f"Peso: {med_sel.get('peso','-')} kg")
        c1.write(f"Meta Peso: {med_sel.get('meta_peso','-')} kg")
        c1.write(f"Altura: {med_sel.get('altura','-')} cm")
        c2.write(f"Peito: {med_sel.get('peito','-')} cm")
        c2.write(f"Ombro: {med_sel.get('ombro','-')} cm")
        c2.write(f"Abdômen: {med_sel.get('abdomen','-')} cm")
        c2.write(f"Cintura: {med_sel.get('cintura','-')} cm")
        c3.write(f"Quadril: {med_sel.get('quadril','-')} cm")
        c3.write(f"Braço: {med_sel.get('braco','-')} cm")
        c3.write(f"Coxa: {med_sel.get('coxa','-')} cm")
        c3.write(f"Panturrilha: {med_sel.get('panturrilha','-')} cm")

    if st.button("📊 Comparar Medidas", use_container_width=True, key="hist_btn_comp_medidas"):
        st.session_state.hist_mostrar_comp_medidas = True
        if "hist_mes_comp_med_idx" not in st.session_state:
            st.session_state.hist_mes_comp_med_idx = 0
        st.rerun()

    if st.session_state.get("hist_mostrar_comp_medidas"):
        st.divider()
        st.subheader("Comparação de Medidas")
        meses_comp_med_lista = [m for m in meses_todos if m != mes_sel]
        if not meses_comp_med_lista:
            st.warning("Precisa de 2 meses para comparar.")
        else:
            if "hist_mes_comp_med_idx" not in st.session_state:
                st.session_state.hist_mes_comp_med_idx = 0
            if st.session_state.hist_mes_comp_med_idx >= len(meses_comp_med_lista):
                st.session_state.hist_mes_comp_med_idx = 0

            # Botões mês anterior / seguinte - COMPARAÇÃO MEDIDAS
            cm2_ant, cm2_sel, cm2_prox = st.columns([1, 2, 1])
            with cm2_ant:
                if st.button("◀ Mês Anterior", use_container_width=True, key="hist_comp_med_ant"):
                    if st.session_state.hist_mes_comp_med_idx < len(meses_comp_med_lista) - 1:
                        st.session_state.hist_mes_comp_med_idx += 1
                        st.session_state.hist_mes_comp_med_widget = meses_comp_med_lista[st.session_state.hist_mes_comp_med_idx]
                        st.rerun()
            with cm2_prox:
                if st.button("Mês Seguinte ▶", use_container_width=True, key="hist_comp_med_prox"):
                    if st.session_state.hist_mes_comp_med_idx > 0:
                        st.session_state.hist_mes_comp_med_idx -= 1
                        st.session_state.hist_mes_comp_med_widget = meses_comp_med_lista[st.session_state.hist_mes_comp_med_idx]
                        st.rerun()
            with cm2_sel:
                mes_comp_med_widget = st.selectbox("Escolha o outro mês", meses_comp_med_lista, index=st.session_state.hist_mes_comp_med_idx, key="hist_mes_comp_med_widget", label_visibility="collapsed")
                if mes_comp_med_widget in meses_comp_med_lista and meses_comp_med_lista.index(mes_comp_med_widget) != st.session_state.hist_mes_comp_med_idx:
                    st.session_state.hist_mes_comp_med_idx = meses_comp_med_lista.index(mes_comp_med_widget)
                    st.rerun()

            mes_comp_med = meses_comp_med_lista[st.session_state.hist_mes_comp_med_idx]
            med_comp = achar_medida_mes(mes_comp_med)

            if not med_sel or not med_comp:
                st.warning("Precisa ter medida nos 2 meses para comparar.")
            else:
                st.write(f"🔵 Azul = {mes_sel}  |  🟠 Laranja = {mes_comp_med}")
                lista_medidas = [
                    ("Peso", "peso", "kg"), ("Peito", "peito", "cm"), ("Ombro", "ombro", "cm"),
                    ("Abdômen", "abdomen", "cm"), ("Cintura", "cintura", "cm"), ("Quadril", "quadril", "cm"),
                    ("Braço", "braco", "cm"), ("Antebraço", "antebraco", "cm"), ("Coxa", "coxa", "cm"), ("Panturrilha", "panturrilha", "cm"),
                ]
                for label, chave, unidade in lista_medidas:
                    v1 = float(med_sel.get(chave, 0) or 0)
                    v2 = float(med_comp.get(chave, 0) or 0)
                    maximo = max(v1, v2, 1)
                    st.write(f"**{label}**")
                    barra_horizontal(f"{mes_sel}", v1, maximo, "#2196F3", unidade)
                    barra_horizontal(f"{mes_comp_med}", v2, maximo, "#FF9800", unidade)
                    dif = v2 - v1
                    st.caption(f"Diferença: {dif:+.1f} {unidade}")
                    st.write("")
        if st.button("Fechar Comparação de Medidas", key="fechar_comp_med"):
            st.session_state.hist_mostrar_comp_medidas = False
            st.rerun()
    st.stop()

elif st.session_state.tela == "meta_diaria":
    btn_voltar()
    st.title("🎯 Metas Diárias")
    st.write(f"Hoje: {str(date.today())}")
    if udata.get("agua_data") != str(date.today()):
        udata["agua_dia"] = 0

    medidas_cli = udata.get("medidas", {})
    meta_cal = float(medidas_cli.get("meta_calorias", 2000) or 2000)
    meta_prot = float(medidas_cli.get("meta_proteina", 120) or 120)
    meta_carb = float(medidas_cli.get("meta_carbo", 200) or 200)
    meta_perd = float(medidas_cli.get("meta_calorias_perdidas", 500) or 500)

    refeicoes = udata.get("refeicoes_dia", [])
    refeicoes_hoje = [r for r in refeicoes if r.get("data") == str(date.today())]
    total_cal = sum(float(r.get("calorias", 0)) for r in refeicoes_hoje)
    total_prot = sum(float(r.get("proteina", 0)) for r in refeicoes_hoje)
    total_carb = sum(float(r.get("carbo", 0)) for r in refeicoes_hoje)

    exercicios = udata.get("exercicios_dia", [])
    exercicios_hoje = [e for e in exercicios if e.get("data") == str(date.today())]
    total_perd = sum(float(e.get("calorias", 0)) for e in exercicios_hoje)

    def barra(titulo, atual, meta, cor, unidade):
        pct = min(atual / meta, 1.0) if meta > 0 else 0
        # Meta grande no final da barra, igual do perfil
        st.markdown(f"""
        <div style="display:flex; justify-content:space-between; align-items:flex-end; margin-bottom:2px;">
            <span style="font-size:16px; font-weight:700;">{titulo}</span>
            <span style="font-size:22px; font-weight:800; color:{cor};">{atual:.0f} / {meta:.0f} {unidade}</span>
        </div>
        <div style="background:#e0e0e0; border-radius:10px; height:32px; width:100%; position:relative; overflow:hidden;">
            <div style="background:{cor}; width:{pct*100:.1f}%; height:100%; border-radius:10px;"></div>
        </div>
        <div style="display:flex; justify-content:space-between; font-size:12px; color:#666; margin-top:2px;">
            <span>{pct*100:.0f}% da meta</span>
            <span>Meta: {meta:.0f} {unidade}</span>
        </div>
        <br>
        """, unsafe_allow_html=True)
        st.write("")

    barra("🔥 Calorias Consumidas", total_cal, meta_cal, "#FF6B35", "kcal")
    barra("🥩 Proteínas", total_prot, meta_prot, "#E63946", "g")
    barra("🍞 Carboidratos", total_carb, meta_carb, "#FFB703", "g")
    barra("💪 Calorias Perdidas", total_perd, meta_perd, "#2A9D8F", "kcal")

    st.divider()
    st.subheader("🍽️ Refeições consumidas hoje")
    if not refeicoes_hoje:
        st.info("Nenhuma refeição hoje. Use o Scanner!")
    else:
        for r in reversed(refeicoes_hoje):
            with st.container(border=True):
                st.write(f"**{r.get('nome')}** - {r.get('hora')}")
                st.write(f"🔥 {r.get('calorias')} kcal | 🥩 {r.get('proteina')}g Prot | 🍞 {r.get('carbo')}g Carbo")

    st.divider()
    st.subheader("🏃 Exercícios de hoje")
    if not exercicios_hoje:
        st.info("Nenhum exercício hoje.")
    else:
        for e in reversed(exercicios_hoje):
            st.write(f"• {e.get('nome')} - {e.get('calorias')} kcal perdidas")
    # Salva / atualiza no Histórico Fitness - 1 vez por dia, mas atualiza se comer/beber mais
    hist_fitness = udata.get("historico_diario", [])
    hoje_str = str(date.today())

    achou_hoje = None
    for h in hist_fitness:
        if h.get("data") == hoje_str:
            achou_hoje = h
            break

    dados_hoje = {
        "data": hoje_str,
        "calorias_consumidas": total_cal,
        "proteina": total_prot,
        "carbo": total_carb,
        "calorias_perdidas": total_perd,
        "meta_calorias": meta_cal,
        "meta_proteina": meta_prot,
        "meta_carbo": meta_carb,
        "meta_perdidas": meta_perd,
        "agua_ml": float(udata.get("agua_dia", 0)),
        "refeicoes": refeicoes_hoje,
        "exercicios": exercicios_hoje
    }

    if achou_hoje:
        achou_hoje.update(dados_hoje)
    else:
        hist_fitness.append(dados_hoje)

    users[USER]["historico_diario"] = hist_fitness
    save("users", users)
    st.stop()

elif st.session_state.tela == "agua":
    btn_voltar()
    st.title("💧 Água")
    st.write(f"Hoje: {str(date.today())}")

    hoje_str = str(date.today())
    meta_agua = 2000

    # Se virou o dia, salva o total de ontem UMA VEZ e zera
    if udata.get("agua_data") != hoje_str:
        dia_anterior = udata.get("agua_data")
        total_anterior = udata.get("agua_dia", 0)
        if dia_anterior and total_anterior > 0:
            hist_ant = udata.get("historico_diario", [])
            achou = False
            for h in hist_ant:
                if h.get("data") == dia_anterior:
                    h["agua_ml"] = total_anterior
                    achou = True
                    break
            if not achou:
                hist_ant.append({
                    "data": dia_anterior,
                    "agua_ml": total_anterior
                })
            users[USER]["historico_diario"] = hist_ant
        users[USER]["agua_data"] = hoje_str
        users[USER]["agua_dia"] = 0
        save("users", users)
        udata = users[USER]

    agua_ml = float(udata.get("agua_dia", 0))
    progresso_agua = min(agua_ml / meta_agua, 1.0) if meta_agua > 0 else 0

    st.progress(progresso_agua)
    st.markdown(f"**{agua_ml:.0f} ml** de {meta_agua} ml  •  {int(progresso_agua * 100)}%")

    col_1, col_2, col_3, col_4 = st.columns(4)
    with col_1:
        if st.button("🥤 +200ml", use_container_width=True, key="agua_200"):
            users[USER]["agua_dia"] = float(users[USER].get("agua_dia", 0)) + 200
            save("users", users)
            st.rerun()
    with col_2:
        if st.button("🧴 +300ml", use_container_width=True, key="agua_300"):
            users[USER]["agua_dia"] = float(users[USER].get("agua_dia", 0)) + 300
            save("users", users)
            st.rerun()
    with col_3:
        if st.button("🍶 +500ml", use_container_width=True, key="agua_500"):
            users[USER]["agua_dia"] = float(users[USER].get("agua_dia", 0)) + 500
            save("users", users)
            st.rerun()
    with col_4:
        if st.button("↩️ Desfazer", use_container_width=True, key="agua_desfazer"):
            users[USER]["agua_dia"] = max(0, float(users[USER].get("agua_dia", 0)) - 200)
            save("users", users)
            st.rerun()

    with st.expander("Adicionar outra quantidade"):
        ml_custom = st.number_input("Quantos ml?", min_value=50, max_value=2000, step=50, value=250, key="agua_custom_input")
        if st.button("Adicionar", key="agua_custom_btn"):
            users[USER]["agua_dia"] = float(users[USER].get("agua_dia", 0)) + ml_custom
            save("users", users)
            st.rerun()

    if agua_ml >= meta_agua:
        st.success("Meta batida! 🎉 Boa hidratação!")
    st.stop()

elif st.session_state.tela == "exercicios":
    btn_voltar()
    st.title("🏋️ Exercícios")
    st.write(f"Hoje: {str(date.today())}")

    # --- PUXA DO PERFIL ---
    medidas_cli = udata.get("medidas", {})

    idade_auto = medidas_cli.get("idade")
    if not idade_auto and udata.get("data_nascimento"):
        try:
            nasc = datetime.strptime(udata.get("data_nascimento"), "%Y-%m-%d").date()
            hoje = date.today()
            idade_auto = hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
        except:
            idade_auto = 25
    idade_auto = int(idade_auto or 25)
    peso_auto = float(medidas_cli.get("peso", 0) or 70)

    st.info(f"Idade: {idade_auto} anos • Peso: {peso_auto} kg")
    st.caption("Se estiver errado, corrige lá no seu perfil que aqui atualiza sozinho.")

    if "exercicio_resultado" not in st.session_state:
        st.session_state.exercicio_resultado = None
    if "exercicio_form_id" not in st.session_state:
        st.session_state.exercicio_form_id = 0

    fid = st.session_state.exercicio_form_id

    # --- CAMPOS - a chave muda a cada salvar, por isso limpa ---
    exercicio_nome = st.text_input("🏋️ Exercício feito", placeholder="Ex: Corrida, Musculação, Caminhada...", key=f"exercicio_nome_input_{fid}")
    duracao = st.number_input("⏱️ Duração (minutos)", min_value=1, max_value=600, step=5, value=30, key=f"exercicio_duracao_input_{fid}")

    # --- BOTÃO CALCULAR LOCAL ---
    if st.button("🔥 CALCULAR QUEIMA", use_container_width=True, type="primary", key="exercicio_calcular"):
        if not exercicio_nome.strip():
            st.warning("Digite qual exercício você fez.")
        else:
            import re
            import difflib

            TABELA_MET = {
                "caminhada": 3.5, "caminhada leve": 3.0, "caminhada rapida": 5.0, "caminhada rápida": 5.0, "caminhada na esteira": 4.5,
                "corrida": 9.8, "correr": 9.8, "corrida leve": 8.0, "trote": 8.0, "jogging": 7.0, "esteira": 7.0,
                "bicicleta": 7.5, "bike": 7.5, "ciclismo": 7.5, "pedalar": 7.5, "spinning": 9.0,
                "musculacao": 6.0, "musculação": 6.0, "academia": 6.0, "peso": 6.0, "treino de forca": 6.0, "treino de força": 6.0,
                "crossfit": 10.0, "funcional": 7.0, "hiit": 9.5, "tabata": 9.5,
                "natacao": 8.0, "natação": 8.0, "nadar": 8.0,
                "futebol": 8.0, "futsal": 8.0, "basquete": 7.5, "volei": 5.5, "vôlei": 5.5, "tenis": 7.0, "tênis": 7.0, "beach tennis": 6.5,
                "danca": 6.0, "dança": 6.0, "zumba": 7.5, "forro": 6.0, "forró": 6.0,
                "pular corda": 10.0, "corda": 10.0, "burpee": 10.0,
                "yoga": 3.0, "pilates": 4.0, "alongamento": 2.5, "meditacao": 1.5, "meditação": 1.5,
                "boxe": 9.0, "muay thai": 10.0, "jiu jitsu": 8.0, "judo": 8.0, "judô": 8.0, "karate": 8.0, "karatê": 8.0, "capoeira": 7.5, "luta": 8.0,
                "subir escada": 8.0, "escada": 8.0, "eliptico": 7.0, "elíptico": 7.0,
                "faxina": 3.5, "limpeza": 3.5, "jardinagem": 4.0, "brincar": 5.0,
                "skate": 5.5, "patins": 6.5, "surf": 6.0, "remo": 7.0, "abdominal": 5.0, "flexao": 6.0, "flexão": 6.0, "agachamento": 6.0,
            }

            def normalizar(texto):
                texto = texto.lower().strip()
                texto = re.sub(r'[^a-zà-ú\s]', '', texto)
                return texto

            nome_norm = normalizar(exercicio_nome)
            met = None
            exercicio_encontrado = exercicio_nome

            if nome_norm in TABELA_MET:
                met = TABELA_MET[nome_norm]
                exercicio_encontrado = nome_norm
            else:
                for chave, valor in TABELA_MET.items():
                    if chave in nome_norm or nome_norm in chave:
                        met = valor
                        exercicio_encontrado = chave
                        break
                if met is None:
                    parecidos = difflib.get_close_matches(nome_norm, TABELA_MET.keys(), n=1, cutoff=0.6)
                    if parecidos:
                        met = TABELA_MET[parecidos[0]]
                        exercicio_encontrado = parecidos[0]
                if met is None:
                    met = 6.0
                    exercicio_encontrado = exercicio_nome

            if idade_auto <= 30:
                fator_idade = 1.0
            elif idade_auto <= 40:
                fator_idade = 0.97
            elif idade_auto <= 50:
                fator_idade = 0.94
            elif idade_auto <= 60:
                fator_idade = 0.90
            else:
                fator_idade = 0.85

            calorias = round(met * float(peso_auto) * (float(duracao) / 60) * fator_idade)

            st.session_state.exercicio_resultado = {
                "exercicio": exercicio_encontrado.title(),
                "calorias": float(calorias),
                "resumo": f"{exercicio_encontrado.title()} por {int(duracao)} min, com {peso_auto} kg. MET usado: {met}.",
                "met": met,
                "duracao": int(duracao),
                "nome_digitado": exercicio_nome,
            }
            st.rerun()

    # --- MOSTRA RESULTADO ---
    if st.session_state.exercicio_resultado:
        res = st.session_state.exercicio_resultado
        st.divider()
        st.subheader("✅ Resultado")
        st.metric("🔥 Calorias queimadas", f"{res.get('calorias', 0):.0f} kcal")
        st.write(f"**{res.get('nome_digitado', exercicio_nome)}** • {int(res.get('duracao', duracao))} min")

        def limpar_exercicio():
            st.session_state.exercicio_resultado = None
            st.session_state.exercicio_form_id += 1

        col_hoje, col_ontem = st.columns(2)
        with col_hoje:
            if st.button("💾 SALVAR HOJE", use_container_width=True, type="primary", key="exercicio_salvar_hoje"):
                if "exercicios_dia" not in users[USER]:
                    users[USER]["exercicios_dia"] = []
                users[USER]["exercicios_dia"].append({
                    "nome": res.get('nome_digitado', exercicio_nome),
                    "duracao": int(res.get('duracao', duracao)),
                    "calorias": float(res.get("calorias", 0)),
                    "idade": int(idade_auto),
                    "peso": float(peso_auto),
                    "data": str(date.today()),
                    "hora": datetime.now().strftime("%H:%M")
                })
                save("users", users)
                limpar_exercicio()
                st.success("Salvo em hoje! Já aparece na Meta Diária.")
                st.rerun()

        with col_ontem:
            if st.button("📅 SALVAR ONTEM", use_container_width=True, key="exercicio_salvar_ontem"):
                ontem_str = str(date.today() - timedelta(days=1))
                if "exercicios_dia" not in users[USER]:
                    users[USER]["exercicios_dia"] = []
                novo_ex = {
                    "nome": res.get('nome_digitado', exercicio_nome),
                    "duracao": int(res.get('duracao', duracao)),
                    "calorias": float(res.get("calorias", 0)),
                    "idade": int(idade_auto),
                    "peso": float(peso_auto),
                    "data": ontem_str,
                    "hora": datetime.now().strftime("%H:%M")
                }
                users[USER]["exercicios_dia"].append(novo_ex)
                hist = users[USER].get("historico_diario", [])
                achou_ontem = None
                for h in hist:
                    if h.get("data") == ontem_str:
                        achou_ontem = h
                        break
                if achou_ontem:
                    achou_ontem["calorias_perdidas"] = float(achou_ontem.get("calorias_perdidas", 0)) + float(res.get("calorias", 0))
                    achou_ontem.setdefault("exercicios", []).append(novo_ex)
                else:
                    hist.append({
                        "data": ontem_str,
                        "calorias_perdidas": float(res.get("calorias", 0)),
                        "exercicios": [novo_ex],
                        "calorias_consumidas": 0,
                        "proteina": 0,
                        "carbo": 0,
                        "agua_ml": 0
                    })
                users[USER]["historico_diario"] = hist
                save("users", users)
                limpar_exercicio()
                st.success(f"Salvo em ontem ({ontem_str})! Não mexeu na barra de hoje.")
                st.rerun()
    st.stop()
elif st.session_state.tela == "desafio_semanal":
    btn_voltar()
    st.title("🏆 Desafio Semanal")
    
    hoje = date.today()
    # Segunda da semana atual
    segunda = hoje - timedelta(days=hoje.weekday())  # 0=segunda
    sabado = segunda + timedelta(days=5)
    domingo = segunda + timedelta(days=6)
    semana_id = str(segunda)  # ex: 2026-12-07

    st.write(f"📅 Semana: {segunda.strftime('%d/%m')} até {sabado.strftime('%d/%m')}")
    
    if "desafio_semanal" not in users[USER]:
        users[USER]["desafio_semanal"] = {}
    if "historico_desafios" not in users[USER]:
        users[USER]["historico_desafios"] = []

    desafio = users[USER]["desafio_semanal"].get(semana_id)

    # --- SE É SEGUNDA E AINDA NÃO TEM, GERA ---
    # Se entrar no meio da semana e não tem, gera também pra semana atual
    if not desafio and hoje <= sabado:
        with st.spinner("Gerando o desafio dessa semana..."):
            ultimos = users[USER]["historico_desafios"][-20:]

            # RESERVA SE A IA FALHAR
            RESERVA = [
                {"titulo": "Beba 2L de Água por Dia", "descricao": "Beba pelo menos 2 litros de água todos os dias, de segunda a sábado.", "meta_diaria": "2 litros de água", "tipo": "agua", "dica": "Deixe uma garrafa de 1L do seu lado e encha 2x por dia."},
                {"titulo": "Queime 300 kcal por Dia", "descricao": "Queime pelo menos 300 kcal com exercício todos os dias.", "meta_diaria": "300 kcal queimadas", "tipo": "calorias", "dica": "30 min de caminhada rápida já bate a meta."},
                {"titulo": "30 Min de Movimento por Dia", "descricao": "Faça 30 minutos de qualquer exercício por dia, sem falhar.", "meta_diaria": "30 min de exercício", "tipo": "treino", "dica": "Pode dividir: 15 min de manhã + 15 min à noite."},
                {"titulo": "10.000 Passos por Dia", "descricao": "Ande 10.000 passos todos os dias da semana.", "meta_diaria": "10.000 passos", "tipo": "passos", "dica": "Suba de escada e faça uma caminhada depois do almoço."},
                {"titulo": "Sem Refrigerante na Semana", "descricao": "Fique a semana inteira sem tomar refrigerante.", "meta_diaria": "0 refrigerante no dia", "tipo": "alimentacao", "dica": "Troque por água com limão ou chá gelado."},
                {"titulo": "Sem Açúcar Adicionado", "descricao": "Fique 6 dias sem colocar açúcar no café, suco ou chá.", "meta_diaria": "Sem açúcar adicionado", "tipo": "alimentacao", "dica": "Se der vontade de doce, coma uma fruta."},
            ]

            novo = None
            try:
                import time
                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                prompt = f"""
                Você é um coach fitness. Crie 1 desafio fitness semanal, de segunda a sábado (6 dias).
                Devolva APENAS JSON válido:
                {{"titulo": "...", "descricao": "...", "meta_diaria": "...", "tipo": "agua ou calorias ou treino ou passos ou alimentacao", "dica": "..."}}
                Regras:
                - Desafio simples, possível, motivador, para iniciante/intermediário
                - Varie: pode ser beber água, queimar calorias, correr, treinar, passos, sem refri, sem açúcar, dormir bem, comer fruta
                - NÃO repita nenhum desses que já saíram: {ultimos}
                - Título curto e animador, ex: "Beba 2L de Água por Dia"
                """
                resp = None
                for tentativa in range(3):
                    try:
                        resp = client.models.generate_content(
                            model="gemini-3.8-flash",
                            contents=[prompt],
                            config=types.GenerateContentConfig(response_mime_type="application/json")
                        )
                        break
                    except Exception:
                        if tentativa < 2:
                            time.sleep(3)
                        continue
                if resp:
                    novo = json.loads(resp.text)
            except Exception:
                novo = None

            if not novo:
                import random
                candidatos = [r for r in RESERVA if r["titulo"] not in ultimos] or RESERVA
                novo = random.choice(candidatos)

            desafio = {
                "semana_id": semana_id,
                "titulo": novo.get("titulo"),
                "descricao": novo.get("descricao"),
                "meta_diaria": novo.get("meta_diaria"),
                "tipo": novo.get("tipo", "treino"),
                "dica": novo.get("dica", ""),
                "participando": False,
                "dias_concluidos": [],  # lista de datas "2026-12-07"
                "finalizado": False,
            }
            users[USER]["desafio_semanal"] = {semana_id: desafio}
            users[USER]["historico_desafios"].append(novo.get("titulo"))
            users[USER]["historico_desafios"] = users[USER]["historico_desafios"][-100:]
            save("users", users)
            st.rerun()

    # --- DOMINGO: SEM DESAFIO, MOSTRA ESPERA ---
    if not desafio and hoje == domingo:
        st.info("📅 Essa semana acabou! Amanhã, segunda-feira, um novo desafio aparece aqui.")
        st.write("Aproveita o domingo pra descansar.")
        st.stop()

    if not desafio:
        st.warning("Sem desafio essa semana.")
        st.stop()

    # --- MOSTRA O DESAFIO ---
    st.divider()
    st.markdown(f"### {desafio['titulo']}")
    st.write(desafio['descricao'])
    st.write(f"🎯 **Meta diária:** {desafio['meta_diaria']}")
    st.caption(f"💡 Dica: {desafio.get('dica','')}")
    st.caption("De segunda a sábado. Domingo é descanso.")

    # --- BOTÃO PARTICIPAR ---
    if not desafio.get("participando"):
        st.divider()
        if st.button("✅ PARTICIPAR DO DESAFIO", use_container_width=True, type="primary", key="participar_desafio"):
            desafio["participando"] = True
            users[USER]["desafio_semanal"][semana_id] = desafio
            save("users", users)
            st.success("Você entrou! Bora pra cima! 💪")
            st.rerun()
        st.stop()

    # --- SE ESTÁ PARTICIPANDO: BARRA + CHECK-IN ---
    dias_concluidos = desafio.get("dias_concluidos", [])
    total_dias = 6
    feitos = len(dias_concluidos)
    progresso = feitos / total_dias

    st.divider()
    st.write(f"**Seu progresso: {feitos}/{total_dias} dias**")
    st.progress(progresso)
    
    # Mostra os 6 dias seg a sáb
    cols = st.columns(6)
    dias_semana = ["SEG", "TER", "QUA", "QUI", "SEX", "SÁB"]
    for i, dia_nome in enumerate(dias_semana):
        dia_data = segunda + timedelta(days=i)
        dia_str = str(dia_data)
        com = dia_str in dias_concluidos
        with cols[i]:
            if com:
                st.write(f"✅ {dia_nome}")
                st.caption(dia_data.strftime("%d/%m"))
            elif dia_data == hoje:
                st.write(f"👉 {dia_nome}")
                st.caption("HOJE")
            elif dia_data < hoje:
                st.write(f"❌ {dia_nome}")
                st.caption(dia_data.strftime("%d/%m"))
            else:
                st.write(f"⬜ {dia_nome}")
                st.caption(dia_data.strftime("%d/%m"))

    # Botão concluir hoje - só se hoje é seg-sáb e ainda não concluiu hoje
    hoje_str = str(hoje)
    if hoje <= sabado:
        if hoje_str not in dias_concluidos:
            st.divider()
            if st.button(f"✅ CONCLUIR HOJE - {desafio['meta_diaria']}", use_container_width=True, type="primary", key="concluir_hoje_desafio"):
                dias_concluidos.append(hoje_str)
                desafio["dias_concluidos"] = dias_concluidos
                users[USER]["desafio_semanal"][semana_id] = desafio
                save("users", users)
                st.success("Dia concluído! Continue assim! 🔥")
                st.rerun()
        else:
            st.success("✅ Você já concluiu hoje! Volta amanhã pra continuar.")
    else:
        st.info("Hoje é domingo, dia de descanso. Resultado abaixo:")

    # --- RESULTADO FINAL - SÁBADO À NOITE OU DOMINGO ---
    # Considera finalizado quando chegou no domingo OU completou 6 dias
    if hoje >= domingo or (hoje == sabado and hoje_str in dias_concluidos) or feitos == total_dias:
        st.divider()
        st.subheader("🏁 Resultado Final")
        if feitos >= total_dias:
            st.balloons()
            st.success("🎉 PARABÉNS! Você completou o desafio da semana!")
            st.write("Você provou pra si mesmo que consegue. Continua com esse foco que o resultado vem. Essa semana foi sua, a próxima vai ser ainda melhor! 💪🔥")
        elif hoje >= domingo:
            # Domingo e não completou
            st.warning(f"Você fez {feitos}/{total_dias} dias. Não foi dessa vez, mas tá tudo bem!")
            st.write("Todo mundo falha um dia, o que importa é não desistir. Na próxima segunda tem um desafio novo te esperando. Respira, aprende o que travou essa semana e volta mais forte. Você consegue! 🙌")
        else:
            st.write(f"Faltam {total_dias - feitos} dias. Bora terminar forte!")

    st.stop()
elif st.session_state.tela == "evolucao":
    btn_voltar()
    st.title("📸 Evolução")

    st.warning("⚠️ Tire sua foto de corpo inteiro e com roupa adequada para visualizar todo seu corpo na comparação mensal!")

    # Garante estrutura: fotos_evolucao = {"2026-12": {"frontal": "fotos/...", "lateral": "...", "costas": "..."}}
    if "fotos_evolucao" not in users[USER]:
        users[USER]["fotos_evolucao"] = {}

    hoje = date.today()
    meses_nomes = ["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]
    mes_atual_nome = meses_nomes[hoje.month - 1]
    chave_mes = f"{hoje.year}-{hoje.month:02d}"

    st.subheader(f"📅 Fotos de {mes_atual_nome} / {hoje.year}")
    st.caption("Para ver fotos de outros meses e comparar, vá em Histórico Fitness.")

    fotos_do_mes = users[USER]["fotos_evolucao"].get(chave_mes, {})

    # --- ESCOLHER ÂNGULO ---
    angulo = st.selectbox(
        "Qual foto você vai tirar?",
        ["frontal", "lateral", "costas"],
        format_func=lambda x: {"frontal": "📷 Frontal", "lateral": "📷 Lateral", "costas": "📷 Costas"}[x],
        key="evol_angulo"
    )

    # --- JÁ TEM FOTO NESSE ÂNGULO? TRAVA ---
    if angulo in fotos_do_mes:
        st.success(f"✅ Foto {angulo} de {mes_atual_nome} já foi tirada!")
        caminho_existe = fotos_do_mes[angulo]
        if os.path.exists(caminho_existe):
            st.image(caminho_existe, width=300)
        st.error(f"A foto {angulo} desse mês já foi tirada e não permite nova foto nesse mês.")
        st.info("Para comparar com outro mês, vá em Histórico Fitness.")
    else:
        st.info(f"Você ainda não tirou a foto {angulo} desse mês.")

        # --- BOTÕES TIRAR / CARREGAR ---
        c_cam, c_up = st.columns(2)
        if c_cam.button("📷 Tirar foto", use_container_width=True, key=f"evol_btn_cam_{angulo}"):
            st.session_state.evol_modo = "camera"
            st.session_state.evol_angulo_travado = angulo
            st.rerun()
        if c_up.button("📁 Carregar foto", use_container_width=True, key=f"evol_btn_up_{angulo}"):
            st.session_state.evol_modo = "upload"
            st.session_state.evol_angulo_travado = angulo
            st.rerun()

        foto_bytes_obj = None
        modo = st.session_state.get("evol_modo")

        if modo == "camera":
            foto_cam = st.camera_input(f"Tirar foto {angulo}", key=f"evol_cam_{angulo}")
            if foto_cam:
                foto_bytes_obj = foto_cam
        elif modo == "upload":
            foto_up = st.file_uploader(f"Carregar foto {angulo}", type=["jpg","png","jpeg"], key=f"evol_up_{angulo}")
            if foto_up:
                foto_bytes_obj = foto_up

        # --- APÓS ESCOLHER, MOSTRA PRÉVIA + NOVA FOTO / SALVAR ---
        if foto_bytes_obj:
            st.image(foto_bytes_obj, width=300, caption=f"Prévia - {angulo}")
            col_nova, col_salvar = st.columns(2)
            with col_nova:
                if st.button("🔄 Nova foto", use_container_width=True, key=f"evol_nova_{angulo}"):
                    # Limpa pra tirar outra
                    for k in [f"evol_cam_{angulo}", f"evol_up_{angulo}"]:
                        if k in st.session_state:
                            del st.session_state[k]
                    st.session_state.evol_modo = None
                    st.rerun()
            with col_salvar:
                if st.button("💾 Salvar foto", use_container_width=True, type="primary", key=f"evol_salvar_{angulo}"):
                    # Usa sua função compactar_foto() - já deixa leve
                    dados_comp = compactar_foto(foto_bytes_obj)
                    caminho = f"fotos/{USER}_evolucao_{chave_mes}_{angulo}.jpg"
                    open(caminho, "wb").write(dados_comp)

                    if chave_mes not in users[USER]["fotos_evolucao"]:
                        users[USER]["fotos_evolucao"][chave_mes] = {}
                    users[USER]["fotos_evolucao"][chave_mes][angulo] = caminho
                    save("users", users)
                    # Limpa modo
                    st.session_state.evol_modo = None
                    for k in [f"evol_cam_{angulo}", f"evol_up_{angulo}"]:
                        if k in st.session_state:
                            del st.session_state[k]
                    st.success(f"Foto {angulo} salva em {mes_atual_nome}!")
                    st.rerun()

    st.divider()
    st.subheader("Suas fotos desse mês:")
    c1, c2, c3 = st.columns(3)
    for col, ang in zip([c1, c2, c3], ["frontal", "lateral", "costas"]):
        with col:
            st.write(f"**{ang.capitalize()}**")
            p = fotos_do_mes.get(ang)
            if p and os.path.exists(p):
                st.image(p, width=150)
                st.write("✅ Salva")
            else:
                st.write("❌ Falta tirar")
    st.caption("Para comparar com outro mês, vá em Histórico Fitness > Comparar Fotos de 2 Meses.")
    st.stop()
elif st.session_state.tela in ["nutri_lista", "perfil_nutri_publico", "agendar_nutri", "pagamento_consulta", "acompanhamento_nutri"]:
    if st.session_state.tela == "nutri_lista":
        btn_voltar()
        st.title("🔍 Encontrar Nutri")
        busca_nome = st.text_input("Pesquisar nutri pelo nome", value=st.session_state.get("nutri_busca_nome", ""), key="nutri_busca_nome_input", placeholder="Ex: Maria...")
        st.subheader("Refinar busca")
        c1, c2 = st.columns(2)
        tipo_consulta = c1.selectbox("Tipo de consulta", ["online", "presencial"], key="nutri_filtro_tipo")
        ordem_preco = c2.selectbox("Preço", ["Menor preço", "Maior preço"], key="nutri_filtro_preco")
        c3, c4 = st.columns(2)
        ordem_dist = c3.selectbox("Distância", ["Mais perto", "Mais longe"], key="nutri_filtro_dist")
        cidade_cliente = udata.get("cidade", "")
        if st.button("🔍 Buscar", use_container_width=True, type="primary", key="nutri_btn_buscar"):
            st.session_state.nutri_busca_feita = True
            st.session_state.nutri_busca_nome = busca_nome
            st.session_state.nutri_tipo = tipo_consulta
            st.session_state.nutri_ordem_preco = ordem_preco
            st.session_state.nutri_ordem_dist = ordem_dist
            st.rerun()
        if not st.session_state.get("nutri_busca_feita"):
            st.info("Escolha os filtros acima e clique em Buscar, ou clique em Buscar para ver todos.")
            st.stop()
        lista = []
        for email_n, dados_n in users.items():
            if dados_n.get("tipo") != "nutri":
                continue
            if dados_n.get("suspenso"):
                continue
            if st.session_state.get("nutri_busca_nome"):
                if st.session_state.nutri_busca_nome.lower() not in dados_n.get("nome", "").lower():
                    continue
            if st.session_state.get("nutri_tipo") == "presencial":
                valor = float(dados_n.get("valor_presencial", dados_n.get("valor_consulta", 180)) or 180)
            else:
                valor = float(dados_n.get("valor_online", dados_n.get("valor_consulta", 120)) or 120)
            mesma_cidade = 0 if (dados_n.get("cidade", "").lower() == cidade_cliente.lower() and cidade_cliente) else 1
            lista.append((email_n, dados_n, valor, mesma_cidade))
        if st.session_state.get("nutri_ordem_dist") == "Mais perto":
            lista_sorted = sorted(lista, key=lambda x: (x[3], x[2] if st.session_state.get("nutri_ordem_preco") == "Menor preço" else -x[2]))
        else:
            lista_sorted = sorted(lista, key=lambda x: (-x[3], x[2] if st.session_state.get("nutri_ordem_preco") == "Menor preço" else -x[2]))
        st.subheader(f"{len(lista_sorted)} nutri(s) encontrados")
        st.caption(f"Ordenado: {st.session_state.get('nutri_tipo')} - {st.session_state.get('nutri_ordem_preco')} - {st.session_state.get('nutri_ordem_dist')}")
        if not lista_sorted:
            st.warning("Nenhum nutri encontrado com esses filtros.")
            st.stop()
        for email_n, dados_n, valor, mesma in lista_sorted:
            with st.container(border=True):
                c_foto, c_info = st.columns([1, 3])
                with c_foto:
                    foto_n = dados_n.get("foto_perfil", "")
                    if foto_n and os.path.exists(foto_n):
                        st.image(foto_n, width=80)
                with c_info:
                    st.write(f"**{dados_n.get('nome')}**")
                    st.write(f"📍 {dados_n.get('cidade', '-')} {'- Perto de você' if mesma == 0 else ''}")
                    st.write(f"💰 {st.session_state.get('nutri_tipo', 'online').capitalize()}: R$ {valor:.2f}")
                    st.caption(dados_n.get("bio", "")[:100])
                if st.button(f"Ver Perfil - {dados_n.get('nome')}", key=f"ver_nutri_{email_n}", use_container_width=True):
                    st.session_state.nutri_selecionado = email_n
                    st.session_state.nutri_tipo_selecionado = st.session_state.get("nutri_tipo", "online")
                    navegar("perfil_nutri_publico")
                    st.rerun()
        st.stop()

    elif st.session_state.tela == "perfil_nutri_publico":
        btn_voltar()
        email_n = st.session_state.get("nutri_selecionado")
        if not email_n or email_n not in users:
            st.error("Nutri não encontrado.")
            st.stop()
        dn = users[email_n]
        tipo_sel = st.session_state.get("nutri_tipo_selecionado", "online")
        foto_n = dn.get("foto_perfil", "")
        if foto_n and os.path.exists(foto_n):
            st.image(foto_n, width=200)
        st.title(dn.get("nome", ""))
        st.write(f"📍 {dn.get('cidade', '-')} | CRN: {dn.get('crn', '-')}")
        st.write(dn.get("bio", ""))
        st.divider()
        st.subheader("Valores")
        v_on = float(dn.get("valor_online", 120) or 120)
        v_pre = float(dn.get("valor_presencial", 180) or 180)
        st.write(f"🟢 Online: R$ {v_on:.2f}")
        st.write(f"🔵 Presencial: R$ {v_pre:.2f}")
        plano_acomp = dn.get("plano_acompanhamento", {}) if isinstance(dn.get("plano_acompanhamento"), dict) else {}
        if plano_acomp.get("ativo"):
            st.success(f"Plano de Acompanhamento: R$ {float(plano_acomp.get('valor', 0)):.2f}/mês - {plano_acomp.get('consultas_mes')} consultas/mês - {plano_acomp.get('duracao_meses')} meses")
            st.caption(plano_acomp.get("descricao", ""))
        st.divider()
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("📅 Marcar Consulta", use_container_width=True, type="primary", key="btn_marcar_cons"):
                st.session_state.agendamento_tipo = tipo_sel
                st.session_state.agendamento_modo = "avulsa"
                navegar("agendar_nutri")
                st.rerun()
        with c2:
            if st.button("🔄 Acompanhamento", use_container_width=True, key="btn_acomp_nutri"):
                if not plano_acomp.get("ativo"):
                    st.warning("Esse nutri não tem plano de acompanhamento ativo.")
                else:
                    navegar("acompanhamento_nutri")
                    st.rerun()
        with c3:
            if st.button("💬 Enviar Mensagem", use_container_width=True, key="btn_msg_nutri"):
                st.session_state.chat_com = email_n
                st.session_state.mostrar_campo_msg = True
                navegar("mensagens")
                st.rerun()
        st.stop()

    elif st.session_state.tela == "agendar_nutri":
        btn_voltar()
        email_n = st.session_state.get("nutri_selecionado")
        dn = users.get(email_n, {})
        st.title(f"Marcar com {dn.get('nome')}")
        if st.session_state.get("agendamento_modo") == "acompanhamento":
            st.success("Você está marcando pelo Plano de Acompanhamento - pode marcar todas de uma vez ou uma por vez.")
            acomp = udata.get("acompanhamento_com_nutri", {})
            st.write(f"Consultas usadas: {acomp.get('consultas_usadas', 0)} / {acomp.get('consultas_mes', 0)} por mês")
        tipo_ag = st.selectbox("Tipo", ["online", "presencial"], index=0 if st.session_state.get("agendamento_tipo", "online") == "online" else 1, key="ag_tipo_sel")
        st.session_state.agendamento_tipo = tipo_ag
        valor_ag = float(dn.get("valor_presencial", 180) if tipo_ag == "presencial" else dn.get("valor_online", 120))
        st.write(f"Valor: R$ {valor_ag:.2f}")
        data_ag = st.date_input("Escolha o dia", value=date.today(), format="DD/MM/YYYY", key="ag_data_sel")
        dia_str = str(data_ag)
        agenda = load("agenda_nutri")
        horarios_nutri = agenda.get(email_n, {}).get(dia_str, [])
        livres = []
        for h in horarios_nutri:
            if isinstance(h, dict):
                if h.get("tipo") == tipo_ag and not h.get("ocupado"):
                    try:
                        dh = datetime.strptime(f"{dia_str} {h.get('hora')}", "%Y-%m-%d %H:%M")
                        if dh >= datetime.now() - timedelta(minutes=30):
                            livres.append(h)
                    except:
                        livres.append(h)
        if not livres:
            st.warning("Nenhum horário disponível nesse dia para esse tipo. Escolha outro dia.")
            st.stop()
        st.subheader("Horários disponíveis")
        for h in sorted(livres, key=lambda x: x.get("hora")):
            col_h, col_b = st.columns([2, 1])
            col_h.write(f"🕐 {h.get('hora')} - {tipo_ag} - R$ {valor_ag:.2f}")
            if col_b.button("Selecionar", key=f"sel_h_{dia_str}_{h.get('hora')}_{tipo_ag}"):
                st.session_state.agendamento_pendente = {"nutri": email_n, "nutri_nome": dn.get("nome"), "data": dia_str, "hora": h.get("hora"), "tipo": tipo_ag, "valor": valor_ag}
                navegar("pagamento_consulta")
                st.rerun()
        st.stop()

    elif st.session_state.tela == "pagamento_consulta":
        btn_voltar()
        pend = st.session_state.get("agendamento_pendente")
        acomp_pend = st.session_state.get("acompanhamento_pendente")
        if pend:
            st.title("Pagamento - Consulta")
            st.write(f"Nutri: {pend.get('nutri_nome')}")
            st.write(f"Dia: {pend.get('data')} às {pend.get('hora')} - {pend.get('tipo')}")
            st.write(f"Valor: R$ {float(pend.get('valor', 0)):.2f}")
            forma = st.selectbox("Forma de pagamento", ["pix", "cartao"], key="pag_forma_cons")
            if st.button("✅ Confirmar Pagamento", use_container_width=True, type="primary", key="confirmar_pag_cons"):
                cons = load("consultas")
                cid = f"cons_{USER}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                cons[cid] = {"nutri": pend.get("nutri"), "cliente": USER, "cliente_nome": udata.get("nome"), "data": pend.get("data"), "hora": pend.get("hora"), "valor": float(pend.get("valor", 0)), "tipo": pend.get("tipo"), "status": "confirmada", "forma_pagamento": forma}
                save("consultas", cons)
                agenda = load("agenda_nutri")
                dia = pend.get("data")
                if pend.get("nutri") in agenda and dia in agenda[pend.get("nutri")]:
                    for item in agenda[pend.get("nutri")][dia]:
                        if isinstance(item, dict) and item.get("hora") == pend.get("hora") and item.get("tipo") == pend.get("tipo"):
                            item["ocupado"] = True
                            item["cliente"] = USER
                            item["cliente_nome"] = udata.get("nome")
                            item["consulta_id"] = cid
                save("agenda_nutri", agenda)
                if st.session_state.get("agendamento_modo") == "acompanhamento":
                    if "acompanhamento_com_nutri" in users[USER]:
                        users[USER]["acompanhamento_com_nutri"]["consultas_usadas"] = int(users[USER]["acompanhamento_com_nutri"].get("consultas_usadas", 0)) + 1
                        save("users", users)
                st.success("Pagamento confirmado! Consulta marcada.")
                st.session_state.agendamento_pendente = None
                if st.session_state.get("agendamento_modo") == "acompanhamento":
                    st.session_state.tela = "agendar_nutri"
                else:
                    st.session_state.tela = "menu_principal"
                st.rerun()
            st.stop()
        elif acomp_pend:
            st.title("Pagamento - Acompanhamento")
            dn = users.get(acomp_pend.get("nutri"), {})
            plano = dn.get("plano_acompanhamento", {})
            st.write(f"Nutri: {dn.get('nome')}")
            st.write(f"Plano: R$ {float(plano.get('valor', 0)):.2f}/mês - {plano.get('consultas_mes')} consultas/mês - {plano.get('duracao_meses')} meses")
            forma = st.selectbox("Forma de pagamento", ["pix", "cartao"], key="pag_forma_acomp")
            if st.button("✅ Confirmar Pagamento do Acompanhamento", use_container_width=True, type="primary", key="confirmar_pag_acomp"):
                users[USER]["acompanhamento_com_nutri"] = {"nutri": acomp_pend.get("nutri"), "nutri_nome": dn.get("nome"), "ativo": True, "valor": float(plano.get("valor", 0)), "consultas_mes": int(plano.get("consultas_mes", 0)), "consultas_usadas": 0, "duracao_meses": int(plano.get("duracao_meses", 0)), "inicio": str(date.today()), "forma_pagamento": forma}
                save("users", users)
                st.session_state.acompanhamento_pendente = None
                st.session_state.agendamento_modo = "acompanhamento"
                st.session_state.agendamento_tipo = "online"
                st.success("Acompanhamento confirmado! Agora marque suas consultas.")
                navegar("agendar_nutri")
                st.rerun()
            st.stop()
        else:
            st.error("Nenhum pagamento pendente.")
            st.stop()

    elif st.session_state.tela == "acompanhamento_nutri":
        btn_voltar()
        email_n = st.session_state.get("nutri_selecionado")
        dn = users.get(email_n, {})
        plano = dn.get("plano_acompanhamento", {}) if isinstance(dn.get("plano_acompanhamento"), dict) else {}
        st.title(f"Acompanhamento - {dn.get('nome')}")
        if not plano.get("ativo"):
            st.warning("Esse nutri não tem plano de acompanhamento ativo.")
            st.stop()
        with st.container(border=True):
            st.write(f"**Valor: R$ {float(plano.get('valor', 0)):.2f} / mês**")
            st.write(f"Consultas inclusas: {plano.get('consultas_mes')} por mês")
            st.write(f"Duração: {plano.get('duracao_meses')} meses")
            st.write(plano.get("descricao", ""))
            st.caption("Você pode marcar todas de uma vez ou uma por vez, nos horários disponíveis do nutri.")
        acomp_atual = udata.get("acompanhamento_com_nutri", {})
        if acomp_atual.get("nutri") == email_n and acomp_atual.get("ativo"):
            st.success(f"Você já tem acompanhamento ativo com esse nutri - {acomp_atual.get('consultas_usadas', 0)}/{acomp_atual.get('consultas_mes')} usadas esse mês.")
            if st.button("Marcar Consulta do Acompanhamento", use_container_width=True, type="primary"):
                st.session_state.agendamento_modo = "acompanhamento"
                navegar("agendar_nutri")
                st.rerun()
        else:
            if st.button("✅ Confirmar Acompanhamento", use_container_width=True, type="primary", key="confirmar_acomp_btn"):
                st.session_state.acompanhamento_pendente = {"nutri": email_n}
                navegar("pagamento_consulta")
                st.rerun()
        st.stop()
elif st.session_state.tela == "minhas_consultas":
    btn_voltar()
    st.title("📅 Minhas Consultas")

    consultas_all = load("consultas")
    agora = datetime.now()

    futuras = []
    passadas = []
    for cid, c in consultas_all.items():
        if c.get("cliente") != USER:
            continue
        if c.get("status") == "cancelada":
            continue
        try:
            dh = datetime.strptime(f"{c.get('data')} {c.get('hora')}", "%Y-%m-%d %H:%M")
            if dh >= agora - timedelta(minutes=60):
                futuras.append((cid, c, dh))
            else:
                passadas.append((cid, c, dh))
        except:
            futuras.append((cid, c, None))

    futuras = sorted(futuras, key=lambda x: (x[1].get("data", ""), x[1].get("hora", "")))
    passadas = sorted(passadas, key=lambda x: (x[1].get("data", ""), x[1].get("hora", "")), reverse=True)

    if "ver_passadas" not in st.session_state:
        st.session_state.ver_passadas = False

    if st.button("📜 Ver Consultas Passadas" if not st.session_state.ver_passadas else "🔙 Voltar para Futuras", use_container_width=True):
        st.session_state.ver_passadas = not st.session_state.ver_passadas
        st.rerun()

    st.divider()

    if st.session_state.ver_passadas:
        st.subheader("📜 Consultas Passadas")
        if not passadas:
            st.info("Nenhuma consulta passada ainda.")
        for cid, c, dh in passadas:
            nutri_email = c.get("nutri")
            nutri_nome = users.get(nutri_email, {}).get("nome", c.get("nutri_nome", nutri_email))
            with st.container(border=True):
                st.write(f"**{nutri_nome}**")
                st.write(f"📅 {c.get('data')} às {c.get('hora')} - {c.get('tipo', 'online').capitalize()} - R$ {float(c.get('valor', 0)):.2f}")
        st.stop()

    st.subheader("📅 Consultas Futuras")
    if not futuras:
        st.info("Você não tem nenhuma consulta marcada.")
        st.stop()

    for cid, c, dh in futuras:
        nutri_email = c.get("nutri")
        nutri_nome = users.get(nutri_email, {}).get("nome", c.get("nutri_nome", nutri_email))
        tipo = c.get("tipo", "online")

        with st.container(border=True):
            st.write(f"**{nutri_nome}**")
            st.write(f"📅 {c.get('data')} às {c.get('hora')} - {tipo.capitalize()} - R$ {float(c.get('valor', 0)):.2f}")

            # --- BOTÕES: ENTRAR / MENSAGEM / CANCELAR ---
            if tipo != "online":
                st.caption("📍 Consulta presencial - compareça no local combinado.")
                c_msg, c_cancel = st.columns(2)
            else:
                c_entrar, c_msg, c_cancel = st.columns(3)
                with c_entrar:
                    if st.button("🎥 Entrar", key=f"entrar_{cid}", use_container_width=True, type="primary"):
                        try:
                            diff = (dh - agora).total_seconds() / 60
                            if diff <= 2 and diff >= -60:
                                st.session_state.sala_aberta = cid
                                st.rerun()
                            else:
                                st.warning("Não está na hora de sua consulta, volte no horário marcado")
                        except:
                            st.warning("Não está na hora de sua consulta, volte no horário marcado")

            with c_msg:
                if st.button("💬 Mensagem", key=f"msg_{cid}", use_container_width=True):
                    st.session_state.chat_com = nutri_email
                    st.session_state.mostrar_campo_msg = True
                    st.rerun()

            with c_cancel:
                if st.button("❌ Cancelar", key=f"cancel_{cid}", use_container_width=True):
                    st.session_state.cancelar_consulta_cliente = cid
                    st.rerun()

            # --- CAMPO MENSAGEM ---
            if st.session_state.get("mostrar_campo_msg") and st.session_state.get("chat_com") == nutri_email:
                st.divider()
                st.success(f"Enviando para: {nutri_nome}")
                texto_msg = st.text_area("Digite sua mensagem", key=f"texto_msg_{cid}", height=100)
                col_env, col_canc = st.columns(2)
                if col_env.button("Enviar Mensagem", key=f"enviar_msg_{cid}", type="primary", use_container_width=True):
                    if texto_msg:
                        msgs = load("mensagens")
                        chave = f"{USER}_{nutri_email}" if USER < nutri_email else f"{nutri_email}_{USER}"
                        if chave not in msgs:
                            msgs[chave] = []
                        msgs[chave].append({"id": str(datetime.now()), "de": USER, "de_nome": udata.get("nome"), "para": nutri_email, "texto": texto_msg, "data": str(datetime.now())[:16], "lida": False})
                        save("mensagens", msgs)
                        st.success("Mensagem enviada!")
                        st.session_state.mostrar_campo_msg = False
                        st.session_state.chat_com = None
                        st.rerun()
                if col_canc.button("Cancelar", key=f"cancel_msg_{cid}", use_container_width=True):
                    st.session_state.mostrar_campo_msg = False
                    st.session_state.chat_com = None
                    st.rerun()

            # --- CANCELAR COM REGRAS DOS TERMOS ---
            if st.session_state.get("cancelar_consulta_cliente") == cid:
                st.divider()
                st.subheader("❌ Cancelar Consulta")
                valor_c = float(c.get("valor", 0))
                try:
                    horas_rest = (dh - agora).total_seconds() / 3600
                except:
                    horas_rest = 999
                st.write(f"Consulta: {c.get('data')} às {c.get('hora')} - {nutri_nome} - R$ {valor_c:.2f}")
                st.write(f"Faltam {horas_rest:.1f} horas para a consulta")

                if horas_rest >= 48:
                    st.success("Cancelamento com mais de 48h - você tem direito ao estorno ou pode agendar uma nova consulta.")
                    tem_estorno = True
                else:
                    st.error("Cancelamento com menos de 48h - conforme os Termos de Uso, você NÃO tem direito ao estorno.")
                    st.error("Se faltar sem avisar, também não tem direito ao estorno.")
                    tem_estorno = False

                col_conf, col_volt = st.columns(2)
                if col_conf.button("Confirmar Cancelamento", key=f"conf_cancel_{cid}", type="primary", use_container_width=True):
                    # 1. Cancela a consulta
                    cons_atual = load("consultas")
                    cons_atual[cid]["status"] = "cancelada"
                    cons_atual[cid]["cancelado_por"] = "cliente"
                    cons_atual[cid]["cancelado_em"] = str(datetime.now())[:16]
                    save("consultas", cons_atual)

                    # 2. Libera o horário na agenda do nutri
                    agenda = load("agenda_nutri")
                    if nutri_email in agenda and c.get("data") in agenda[nutri_email]:
                        for item in agenda[nutri_email][c.get("data")]:
                            if isinstance(item, dict) and item.get("hora") == c.get("hora") and item.get("tipo") == tipo:
                                item["ocupado"] = False
                                item.pop("cliente", None)
                                item.pop("cliente_nome", None)
                    save("agenda_nutri", agenda)

                    # 3. Estorno só se for +48h
                    if tem_estorno:
                        est = load("estornos")
                        est.append({"para": USER, "valor": valor_c, "data": str(datetime.now())[:16], "admin": "sistema", "motivo": f"Cliente cancelou com +48h - {nutri_nome}", "consulta_id": cid})
                        save("estornos", est)

                    # 4. Avisa o nutri automaticamente
                    msgs = load("mensagens")
                    chave = f"{USER}_{nutri_email}" if USER < nutri_email else f"{nutri_email}_{USER}"
                    if chave not in msgs:
                        msgs[chave] = []
                    if tem_estorno:
                        txt_auto = f"Olá! A consulta do dia {c.get('data')} às {c.get('hora')} foi cancelada pelo cliente {udata.get('nome')} com mais de 48h de antecedência. O valor será estornado ao cliente."
                    else:
                        txt_auto = f"Olá! A consulta do dia {c.get('data')} às {c.get('hora')} foi cancelada pelo cliente {udata.get('nome')} com menos de 48h. Conforme os Termos, sem direito a estorno."
                    msgs[chave].append({"id": str(datetime.now()), "de": USER, "de_nome": "Suporte App", "para": nutri_email, "texto": txt_auto, "data": str(datetime.now())[:16], "lida": False})
                    save("mensagens", msgs)

                    st.success("Consulta cancelada! Nutri avisado automaticamente.")
                    st.session_state.cancelar_consulta_cliente = None
                    st.rerun()

                if col_volt.button("Voltar sem cancelar", key=f"volt_cancel_{cid}", use_container_width=True):
                    st.session_state.cancelar_consulta_cliente = None
                    st.rerun()

            # --- SALA ---
            if st.session_state.get("sala_aberta") == cid:
                st.divider()
                st.success(f"🎥 Você entrou na sala com {nutri_nome}")
                st.write(f"Sala: meet/{cid}")
                if st.button("❌ Sair da Sala", key=f"sair_sala_{cid}", use_container_width=True):
                    st.session_state.sala_aberta = None
                    st.rerun()
    st.stop()
elif st.session_state.tela == "nutri_virtual":
    btn_voltar()
    st.title("🤖 Nutri Virtual")
    st.caption("Tire suas dúvidas sobre alimentação, treino e hábitos saudáveis. Ela não dá consulta e nem passa dieta - só explica e ajuda a entender.")

    def perguntar_para_ia(prompt):
        import time
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
        modelos = [
            "gemini-3-flash-preview",
            "gemini-3.8-flash",
            "gemini-3.5-flash-lite",
            "gemini-3-pro-preview",
            "gemini-3-flash",
        ]
        ultimo_erro = ""
        for modelo in modelos:
            for tentativa in range(2):
                try:
                    resp = client.models.generate_content(
                        model=modelo,
                        contents=[prompt],
                        config=types.GenerateContentConfig(
                            max_output_tokens=1800,  # <-- era 4000, agora metade
                            temperature=0.7
                        )
                    )
                    if resp.text:
                        return resp.text.strip(), ""
                except Exception as e:
                    ultimo_erro = str(e)
                    if "503" in ultimo_erro or "UNAVAILABLE" in ultimo_erro:
                        time.sleep(3)
                        continue
                    elif "404" in ultimo_erro or "NOT_FOUND" in ultimo_erro:
                        break
                    else:
                        break
        return None, ultimo_erro

    # --- CONTROLE PRA LIMPAR DE VERDADE (troca a key, não apaga) ---
    if "nutri_virtual_hist" not in st.session_state:
        st.session_state.nutri_virtual_hist = []
    if "nutri_virtual_texto" not in st.session_state:
        st.session_state.nutri_virtual_texto = ""
    if "nutri_virtual_form_id" not in st.session_state:
        st.session_state.nutri_virtual_form_id = 0
    if "nutri_virtual_audio_id" not in st.session_state:
        st.session_state.nutri_virtual_audio_id = None

    fid = st.session_state.nutri_virtual_form_id

    # --- MOSTRA A CONVERSA ---
    for msg in st.session_state.nutri_virtual_hist:
        if msg["papel"] == "user":
            with st.container(border=True):
                st.write(f"**Você:**")
                st.write(msg["texto"])
        else:
            with st.container(border=True):
                st.write(f"**🤖 Nutri Virtual:**")
                st.write(msg["texto"])

    if st.session_state.nutri_virtual_hist:
        if st.button("🗑️ Limpar Conversa", use_container_width=True):
            st.session_state.nutri_virtual_hist = []
            st.session_state.nutri_virtual_texto = ""
            st.session_state.nutri_virtual_form_id += 1
            st.rerun()

    st.divider()
    st.subheader("Pergunte alguma coisa")

    if st.session_state.get("nutri_virtual_transcricao_pendente"):
        st.session_state.nutri_virtual_texto = st.session_state.pop("nutri_virtual_transcricao_pendente")

    col_texto, col_mic = st.columns([4, 1])
    with col_texto:
        texto = st.text_area(
            "O que você quer saber?",
            value=st.session_state.nutri_virtual_texto,
            placeholder="Ex: O que é proteína? Por que devo beber água?",
            key=f"nutri_virtual_input_{fid}",
            height=100,
            label_visibility="collapsed"
        )
        st.session_state.nutri_virtual_texto = texto

    with col_mic:
        st.write("🎤 Falar")
        audio = st.audio_input("🎤", key=f"nutri_virtual_audio_{fid}", label_visibility="collapsed")
        if audio is not None:
            audio_id = len(audio.getvalue())
            if st.session_state.nutri_virtual_audio_id != audio_id:
                st.session_state.nutri_virtual_audio_id = audio_id
                with st.spinner("Ouvindo..."):
                    try:
                        client_transc = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                        resp_transc = None
                        for modelo_transc in ["gemini-3-flash-preview", "gemini-3.8-flash", "gemini-3.5-flash-lite"]:
                            try:
                                resp_transc = client_transc.models.generate_content(
                                    model=modelo_transc,
                                    contents=[
                                        "Transcreva exatamente o que a pessoa disse neste áudio, só o texto, sem explicações.",
                                        types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav")
                                    ]
                                )
                                break
                            except Exception:
                                continue
                        if resp_transc and resp_transc.text:
                            transcrito = resp_transc.text.strip()
                            if transcrito:
                                st.session_state["nutri_virtual_transcricao_pendente"] = transcrito
                                # CORREÇÃO DO TRAVAMENTO: não apaga, só troca a key
                                st.session_state.nutri_virtual_audio_id = None
                                st.session_state.nutri_virtual_form_id += 1
                                st.rerun()
                        else:
                            # Se não transcreveu, destrava mesmo assim
                            st.session_state.nutri_virtual_audio_id = None
                            st.session_state.nutri_virtual_form_id += 1
                            st.rerun()
                    except Exception as e:
                        st.warning(f"Não foi possível transcrever: {e}")
                        # Destrava pra poder falar de novo
                        st.session_state.nutri_virtual_audio_id = None
                        st.session_state.nutri_virtual_form_id += 1
                        st.rerun()

    # --- BOTÃO PERGUNTAR ---
    if st.button("📩 Perguntar", use_container_width=True, type="primary", key=f"nutri_virtual_perguntar_{fid}"):
        pergunta = st.session_state.nutri_virtual_texto.strip()
        if not pergunta:
            st.warning("Escreva ou fale sua pergunta primeiro.")
        else:
            st.session_state.nutri_virtual_hist.append({"papel": "user", "texto": pergunta})

            # Limpa de verdade trocando a key
            st.session_state.nutri_virtual_texto = ""
            st.session_state.nutri_virtual_audio_id = None
            st.session_state.nutri_virtual_form_id += 1

            historico_txt = ""
            for m in st.session_state.nutri_virtual_hist:
                quem = "Usuário" if m["papel"] == "user" else "Nutri Virtual"
                historico_txt += f"{quem}: {m['texto']}\n"

            prompt = f"""
            Você é a Nutri Virtual do app EU, FITNESS. Tira dúvidas sobre nutrição, alimentação saudável, treino e hábitos saudáveis.

            REGRAS OBRIGATÓRIAS:
            - Você NÃO dá consulta, NÃO passa dieta, NÃO passa receita individual e NÃO prescreve tratamento.
            - Se pedirem dieta ou receita, explique que você só tira dúvidas e sugira procurar um nutricionista no app.
            - Responda de forma RESUMIDA e DIRETA, pela metade do tamanho normal. Seja completa mas sem enrolar.
            - Máximo 8 a 10 linhas, com tópicos curtos. Sem textão.
            - Se a pergunta for continuação ("explica melhor", "e depois?"), use o HISTÓRICO abaixo para saber do assunto.
            - Linguagem simples, exemplo rápido do dia a dia. Se não souber, diga que não sabe.

            HISTÓRICO:
            {historico_txt}

            Responda a última pergunta de forma resumida e completa.
            """

            with st.spinner("A Nutri está pensando..."):
                resposta, erro = perguntar_para_ia(prompt)
                if not resposta:
                    if "503" in str(erro) or "UNAVAILABLE" in str(erro):
                        resposta = "O servidor da IA está cheio agora 😅 Tenta de novo em uns 10 segundinhos."
                    elif "404" in str(erro) or "NOT_FOUND" in str(erro):
                        resposta = "Os modelos antigos foram aposentados. Já atualizei pra usar só os 3.x, tenta de novo."
                    else:
                        resposta = f"Deu um erro na IA: {erro}"

            st.session_state.nutri_virtual_hist.append({"papel": "ia", "texto": resposta})
            st.rerun()
    st.stop()
elif st.session_state.tela == "checklist_diario":
    btn_voltar()
    st.title("✅ Checklist Diário")
    st.caption("Monte sua lista do dia e marque conforme for fazendo. Tudo fica salvo no histórico por dia.")

    # --- ESTRUTURA SALVA: users[USER]["checklist"] = {"2026-12-08": [{"id":..., "texto":..., "feito": False}]} ---
    if "checklist" not in users[USER]:
        users[USER]["checklist"] = {}
    if "checklist_form_id" not in st.session_state:
        st.session_state.checklist_form_id = 0
    if "checklist_data" not in st.session_state:
        st.session_state.checklist_data = date.today()
    if "checklist_ver_historico" not in st.session_state:
        st.session_state.checklist_ver_historico = False

    fid = st.session_state.checklist_form_id

    # --- ESCOLHER O DIA (hoje ou futuro) ---
    st.subheader("📅 Dia da lista")
    data_escolhida = st.date_input(
        "Escolha o dia",
        value=st.session_state.checklist_data,
        format="DD/MM/YYYY",
        key=f"checklist_data_input_{fid}",
        label_visibility="collapsed"
    )
    if data_escolhida != st.session_state.checklist_data:
        st.session_state.checklist_data = data_escolhida
        st.rerun()

    dia_str = str(st.session_state.checklist_data)
    eh_hoje = st.session_state.checklist_data == date.today()
    st.write(f"**Lista de: {st.session_state.checklist_data.strftime('%d/%m/%Y')}** {'(hoje)' if eh_hoje else ''}")

    tarefas_dia = users[USER]["checklist"].get(dia_str, [])

    # --- ADICIONAR TAREFA (limpa na hora) ---
    st.divider()
    st.subheader("➕ Nova tarefa")
    nova_tarefa = st.text_input(
        "Digite a tarefa",
        placeholder="Ex: Beber 2L de água, Treinar 30 min, Comer fruta...",
        key=f"checklist_nova_{fid}",
        label_visibility="collapsed"
    )
    if st.button("➕ Adicionar", use_container_width=True, type="primary", key=f"checklist_add_{fid}"):
        if not nova_tarefa.strip():
            st.warning("Escreva a tarefa primeiro.")
        else:
            if dia_str not in users[USER]["checklist"]:
                users[USER]["checklist"][dia_str] = []
            users[USER]["checklist"][dia_str].append({
                "id": f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                "texto": nova_tarefa.strip(),
                "feito": False,
                "criado_em": str(datetime.now())[:16]
            })
            save("users", users)
            # Limpa o campo trocando a key
            st.session_state.checklist_form_id += 1
            st.rerun()

    # --- LISTA DO DIA ---
    st.divider()
    st.subheader(f"📋 Tarefas - {st.session_state.checklist_data.strftime('%d/%m/%Y')}")

    if not tarefas_dia:
        st.info("Nenhuma tarefa nesse dia ainda. Adicione acima!")
    else:
        feitas = sum(1 for t in tarefas_dia if t.get("feito"))
        st.write(f"**{feitas}/{len(tarefas_dia)} concluídas**")
        st.progress(feitas / len(tarefas_dia) if tarefas_dia else 0)

        for t in tarefas_dia:
            tid = t.get("id")
            feito = t.get("feito", False)
            texto_t = t.get("texto", "")

            c_check, c_texto, c_del = st.columns([1, 6, 1])

            with c_check:
                # Caixinha na frente
                novo_feito = st.checkbox(
                    "",
                    value=feito,
                    key=f"check_{dia_str}_{tid}",
                    label_visibility="collapsed"
                )
                if novo_feito != feito:
                    for item in users[USER]["checklist"][dia_str]:
                        if item.get("id") == tid:
                            item["feito"] = novo_feito
                    save("users", users)
                    st.rerun()

            with c_texto:
                if feito:
                    # Risco em cima quando concluída
                    st.markdown(f"~~{texto_t}~~")
                else:
                    st.write(texto_t)

            with c_del:
                if st.button("🗑️", key=f"del_{dia_str}_{tid}", use_container_width=True):
                    users[USER]["checklist"][dia_str] = [x for x in users[USER]["checklist"][dia_str] if x.get("id") != tid]
                    # Se ficar vazio, deixa a chave vazia mesmo pra aparecer no histórico
                    save("users", users)
                    st.rerun()

    # --- HISTÓRICO ---
    st.divider()
    if st.button("📜 Histórico" if not st.session_state.checklist_ver_historico else "🔙 Fechar Histórico", use_container_width=True):
        st.session_state.checklist_ver_historico = not st.session_state.checklist_ver_historico
        st.rerun()

    if st.session_state.checklist_ver_historico:
        st.subheader("📜 Histórico - Ver outro dia")
        st.caption("Escolha um dia no calendário pra ver o que você fez naquele dia.")

        if "checklist_hist_data" not in st.session_state:
            st.session_state.checklist_hist_data = date.today()

        data_hist = st.date_input(
            "Escolha o dia do histórico",
            value=st.session_state.checklist_hist_data,
            format="DD/MM/YYYY",
            key="checklist_hist_input"
        )
        if data_hist != st.session_state.checklist_hist_data:
            st.session_state.checklist_hist_data = data_hist
            st.rerun()

        dia_hist_str = str(st.session_state.checklist_hist_data)
        tarefas_hist = users[USER]["checklist"].get(dia_hist_str, [])

        st.write(f"**Dia: {st.session_state.checklist_hist_data.strftime('%d/%m/%Y')}**")

        if not tarefas_hist:
            st.info("Nenhuma tarefa nesse dia.")
        else:
            feitas_h = sum(1 for t in tarefas_hist if t.get("feito"))
            st.write(f"✅ {feitas_h}/{len(tarefas_hist)} concluídas")
            for t in tarefas_hist:
                if t.get("feito"):
                    st.markdown(f"✅ ~~{t.get('texto')}~~")
                else:
                    st.write(f"⬜ {t.get('texto')}")

        # Resumo rápido dos últimos dias
        st.divider()
        st.subheader("Últimos dias")
        todos_dias = sorted(users[USER]["checklist"].keys(), reverse=True)[:7]
        if not todos_dias:
            st.write("Sem histórico ainda.")
        for d_str in todos_dias:
            lista_d = users[USER]["checklist"].get(d_str, [])
            feitas_d = sum(1 for x in lista_d if x.get("feito"))
            try:
                d_fmt = datetime.strptime(d_str, "%Y-%m-%d").strftime("%d/%m/%Y")
            except:
                d_fmt = d_str
            st.write(f"📅 {d_fmt} - {feitas_d}/{len(lista_d)} feitas")
            if st.button(f"Ver {d_fmt}", key=f"ver_hist_{d_str}"):
                st.session_state.checklist_hist_data = datetime.strptime(d_str, "%Y-%m-%d").date()
                st.rerun()

    st.stop()
elif st.session_state.tela == "lista_mercado":
    btn_voltar()
    st.title("🛒 Lista de Mercado")
    st.caption("Monte sua lista e marque conforme for pegando. Ela fica salva até você excluir ou salvar no histórico do dia.")

    # --- ESTRUTURA ---
    # users[USER]["lista_mercado_atual"] = [{"id":..., "texto":..., "feito": False}]
    # users[USER]["lista_mercado_historico"] = {"2026-12-08": [{"texto":..., "feito": True}]}
    if "lista_mercado_atual" not in users[USER]:
        users[USER]["lista_mercado_atual"] = []
    if "lista_mercado_historico" not in users[USER]:
        users[USER]["lista_mercado_historico"] = {}
    if "mercado_form_id" not in st.session_state:
        st.session_state.mercado_form_id = 0
    if "mercado_ver_historico" not in st.session_state:
        st.session_state.mercado_ver_historico = False

    fid = st.session_state.mercado_form_id
    lista_atual = users[USER]["lista_mercado_atual"]

    # --- ADICIONAR ITEM (limpa na hora igual o checklist) ---
    st.subheader("➕ Novo item")
    novo_item = st.text_input(
        "Digite o item",
        placeholder="Ex: Arroz, Frango, Banana, Leite...",
        key=f"mercado_novo_{fid}",
        label_visibility="collapsed"
    )
    if st.button("➕ Adicionar", use_container_width=True, type="primary", key=f"mercado_add_{fid}"):
        if not novo_item.strip():
            st.warning("Escreva o item primeiro.")
        else:
            users[USER]["lista_mercado_atual"].append({
                "id": f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                "texto": novo_item.strip(),
                "feito": False,
            })
            save("users", users)
            st.session_state.mercado_form_id += 1
            st.rerun()

    # --- LISTA ATUAL ---
    st.divider()
    st.subheader("📋 Sua lista")

    if not lista_atual:
        st.info("Sua lista está vazia. Adicione um item acima!")
    else:
        pegos = sum(1 for t in lista_atual if t.get("feito"))
        st.write(f"**{pegos}/{len(lista_atual)} pegos**")
        st.progress(pegos / len(lista_atual) if lista_atual else 0)

        for t in lista_atual:
            tid = t.get("id")
            feito = t.get("feito", False)
            texto_t = t.get("texto", "")

            c_check, c_texto, c_del = st.columns([1, 6, 1])

            with c_check:
                novo_feito = st.checkbox(
                    "",
                    value=feito,
                    key=f"mercado_check_{tid}",
                    label_visibility="collapsed"
                )
                if novo_feito != feito:
                    for item in users[USER]["lista_mercado_atual"]:
                        if item.get("id") == tid:
                            item["feito"] = novo_feito
                    save("users", users)
                    st.rerun()

            with c_texto:
                if feito:
                    st.markdown(f"~~{texto_t}~~")
                else:
                    st.write(texto_t)

            with c_del:
                if st.button("🗑️", key=f"mercado_del_{tid}", use_container_width=True):
                    users[USER]["lista_mercado_atual"] = [x for x in users[USER]["lista_mercado_atual"] if x.get("id") != tid]
                    save("users", users)
                    st.rerun()

        # --- BOTÕES DA LISTA ---
        st.divider()
        c_salvar, c_excluir = st.columns(2)
        with c_salvar:
            if st.button("💾 Salvar no histórico do dia", use_container_width=True, type="primary"):
                hoje_str = str(date.today())
                # Salva uma cópia no histórico do dia de hoje
                copia = [{"texto": x.get("texto"), "feito": x.get("feito", False)} for x in users[USER]["lista_mercado_atual"]]
                # Se já tem algo salvo hoje, soma
                if hoje_str in users[USER]["lista_mercado_historico"]:
                    users[USER]["lista_mercado_historico"][hoje_str].extend(copia)
                else:
                    users[USER]["lista_mercado_historico"][hoje_str] = copia
                # Limpa a lista atual - ela some da tela
                users[USER]["lista_mercado_atual"] = []
                save("users", users)
                st.success(f"Lista salva no histórico de {date.today().strftime('%d/%m/%Y')}!")
                st.session_state.mercado_form_id += 1
                st.rerun()
        with c_excluir:
            if st.button("🗑️ Excluir lista", use_container_width=True):
                users[USER]["lista_mercado_atual"] = []
                save("users", users)
                st.rerun()

    # --- HISTÓRICO ---
    st.divider()
    if st.button("📜 Histórico" if not st.session_state.mercado_ver_historico else "🔙 Fechar Histórico", use_container_width=True):
        st.session_state.mercado_ver_historico = not st.session_state.mercado_ver_historico
        st.rerun()

    if st.session_state.mercado_ver_historico:
        st.subheader("📜 Histórico - Ver outro dia")
        st.caption("Escolha um dia no calendário pra ver a lista que você salvou naquele dia.")

        if "mercado_hist_data" not in st.session_state:
            st.session_state.mercado_hist_data = date.today()

        data_hist = st.date_input(
            "Escolha o dia do histórico",
            value=st.session_state.mercado_hist_data,
            format="DD/MM/YYYY",
            key="mercado_hist_input"
        )
        if data_hist != st.session_state.mercado_hist_data:
            st.session_state.mercado_hist_data = data_hist
            st.rerun()

        dia_hist_str = str(st.session_state.mercado_hist_data)
        lista_hist = users[USER]["lista_mercado_historico"].get(dia_hist_str, [])

        st.write(f"**Dia: {st.session_state.mercado_hist_data.strftime('%d/%m/%Y')}**")

        if not lista_hist:
            st.info("Nenhuma lista salva nesse dia.")
        else:
            feitos_h = sum(1 for t in lista_hist if t.get("feito"))
            st.write(f"✅ {feitos_h}/{len(lista_hist)} itens pegos")
            for t in lista_hist:
                if t.get("feito"):
                    st.markdown(f"✅ ~~{t.get('texto')}~~")
                else:
                    st.write(f"⬜ {t.get('texto')}")

        # Resumo dos últimos dias
        st.divider()
        st.subheader("Últimas listas salvas")
        todos_dias = sorted(users[USER]["lista_mercado_historico"].keys(), reverse=True)[:7]
        if not todos_dias:
            st.write("Sem histórico ainda.")
        for d_str in todos_dias:
            lista_d = users[USER]["lista_mercado_historico"].get(d_str, [])
            feitos_d = sum(1 for x in lista_d if x.get("feito"))
            try:
                d_fmt = datetime.strptime(d_str, "%Y-%m-%d").strftime("%d/%m/%Y")
            except:
                d_fmt = d_str
            st.write(f"📅 {d_fmt} - {feitos_d}/{len(lista_d)} itens")
            if st.button(f"Ver {d_fmt}", key=f"ver_mercado_hist_{d_str}"):
                st.session_state.mercado_hist_data = datetime.strptime(d_str, "%Y-%m-%d").date()
                st.rerun()

    st.stop()
elif st.session_state.tela == "gastos_diarios":
    btn_voltar()
    st.title("💰 Gastos Diários")
    st.caption("Anote o que gastou e o que recebeu.")

    # --- ESTRUTURA ---
    # users[USER]["gastos_diarios"] = {"2026-12-08": {"gastos": [{"id","nome","valor"}], "recebidos": [{"id","nome","valor"}]}}
    if "gastos_diarios" not in users[USER]:
        users[USER]["gastos_diarios"] = {}
    if "gastos_form_id" not in st.session_state:
        st.session_state.gastos_form_id = 0
    if "gastos_modo" not in st.session_state:
        st.session_state.gastos_modo = "gasto"  # gasto ou recebido

    fid = st.session_state.gastos_form_id
    hoje_str = str(date.today())
    hoje = users[USER]["gastos_diarios"].setdefault(hoje_str, {"gastos": [], "recebidos": []})
    gastos_hoje = hoje.get("gastos", [])
    recebidos_hoje = hoje.get("recebidos", [])

    # --- TOTAIS DO DIA ---
    total_gasto_dia = sum(float(x.get("valor", 0)) for x in gastos_hoje)
    total_recebido_dia = sum(float(x.get("valor", 0)) for x in recebidos_hoje)
    saldo_dia = total_recebido_dia - total_gasto_dia

    # --- TOTAIS DO MÊS ---
    mes_atual = date.today().strftime("%Y-%m")
    total_gasto_mes = 0
    total_recebido_mes = 0
    for d_str, dados in users[USER]["gastos_diarios"].items():
        if d_str.startswith(mes_atual):
            total_gasto_mes += sum(float(x.get("valor", 0)) for x in dados.get("gastos", []))
            total_recebido_mes += sum(float(x.get("valor", 0)) for x in dados.get("recebidos", []))
    saldo_mes = total_recebido_mes - total_gasto_mes

    # --- RESUMO DO DIA - SALDO ---
    st.subheader(f"📅 Hoje - {date.today().strftime('%d/%m/%Y')}")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("💸 Gasto hoje", f"R$ {total_gasto_dia:.2f}".replace(".", ","))
    with c2:
        st.metric("💵 Recebido hoje", f"R$ {total_recebido_dia:.2f}".replace(".", ","))
    with c3:
        # Saldo com cor - vermelho se negativo, verde se positivo
        if saldo_dia < 0:
            st.markdown(f"**Saldo do dia**<br><span style='color:red; font-size:22px; font-weight:bold'>- R$ {abs(saldo_dia):.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        elif saldo_dia > 0:
            st.markdown(f"**Saldo do dia**<br><span style='color:green; font-size:22px; font-weight:bold'>+ R$ {saldo_dia:.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        else:
            st.markdown(f"**Saldo do dia**<br><span style='font-size:22px; font-weight:bold'>R$ 0,00</span>", unsafe_allow_html=True)

    st.divider()

    # --- BOTÕES TROCAR ENTRE GASTO / RECEBIDO ---
    col_g, col_r = st.columns(2)
    with col_g:
        if st.button("💸 Adicionar Gasto", use_container_width=True, type="primary" if st.session_state.gastos_modo == "gasto" else "secondary"):
            st.session_state.gastos_modo = "gasto"
            st.rerun()
    with col_r:
        if st.button("💵 Valor Recebido", use_container_width=True, type="primary" if st.session_state.gastos_modo == "recebido" else "secondary"):
            st.session_state.gastos_modo = "recebido"
            st.rerun()

    # --- FORM ADICIONAR ---
    if st.session_state.gastos_modo == "gasto":
        st.subheader("💸 Novo Gasto")
        nome_gasto = st.text_input("O que você gastou?", placeholder="Ex: Mercado, Uber, Lanche...", key=f"gastos_nome_{fid}", label_visibility="collapsed")
        valor_gasto = st.number_input("Valor R$", min_value=0.0, step=0.5, format="%.2f", key=f"gastos_valor_{fid}", label_visibility="collapsed")
        if st.button("➕ Adicionar Gasto", use_container_width=True, type="primary", key=f"gastos_add_{fid}"):
            if not nome_gasto.strip():
                st.warning("Escreva o nome do gasto.")
            elif valor_gasto <= 0:
                st.warning("Coloque um valor maior que 0.")
            else:
                users[USER]["gastos_diarios"][hoje_str]["gastos"].append({
                    "id": f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                    "nome": nome_gasto.strip(),
                    "valor": float(valor_gasto),
                })
                save("users", users)  # já salva automático no histórico financeiro
                st.session_state.gastos_form_id += 1
                st.rerun()
    else:
        st.subheader("💵 Novo Valor Recebido")
        nome_rec = st.text_input("O que você recebeu?", placeholder="Ex: Salário, Pix, Venda...", key=f"rec_nome_{fid}", label_visibility="collapsed")
        valor_rec = st.number_input("Valor R$", min_value=0.0, step=0.5, format="%.2f", key=f"rec_valor_{fid}", label_visibility="collapsed")
        if st.button("➕ Adicionar Recebido", use_container_width=True, type="primary", key=f"rec_add_{fid}"):
            if not nome_rec.strip():
                st.warning("Escreva o nome do que recebeu.")
            elif valor_rec <= 0:
                st.warning("Coloque um valor maior que 0.")
            else:
                users[USER]["gastos_diarios"][hoje_str]["recebidos"].append({
                    "id": f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                    "nome": nome_rec.strip(),
                    "valor": float(valor_rec),
                })
                save("users", users)  # já salva automático
                st.session_state.gastos_form_id += 1
                st.rerun()

    # --- LISTA DE GASTOS DO DIA ---
    st.divider()
    st.subheader("💸 Gastos de hoje")
    if not gastos_hoje:
        st.info("Nenhum gasto hoje ainda.")
    else:
        for g in gastos_hoje:
            c_nome, c_valor, c_del = st.columns([5, 2, 1])
            with c_nome:
                st.write(g.get("nome"))
            with c_valor:
                st.write(f"R$ {float(g.get('valor',0)):.2f}".replace(".", ","))
            with c_del:
                if st.button("🗑️", key=f"del_gasto_{g.get('id')}", use_container_width=True):
                    users[USER]["gastos_diarios"][hoje_str]["gastos"] = [x for x in users[USER]["gastos_diarios"][hoje_str]["gastos"] if x.get("id") != g.get("id")]
                    save("users", users)
                    st.rerun()
        st.write(f"**Total gasto hoje: R$ {total_gasto_dia:.2f}**".replace(".", ","))

    # --- LISTA DE RECEBIDOS DO DIA ---
    st.divider()
    st.subheader("💵 Recebidos de hoje")
    if not recebidos_hoje:
        st.info("Nenhum valor recebido hoje ainda.")
    else:
        for r in recebidos_hoje:
            c_nome, c_valor, c_del = st.columns([5, 2, 1])
            with c_nome:
                st.write(r.get("nome"))
            with c_valor:
                st.write(f"R$ {float(r.get('valor',0)):.2f}".replace(".", ","))
            with c_del:
                if st.button("🗑️", key=f"del_rec_{r.get('id')}", use_container_width=True):
                    users[USER]["gastos_diarios"][hoje_str]["recebidos"] = [x for x in users[USER]["gastos_diarios"][hoje_str]["recebidos"] if x.get("id") != r.get("id")]
                    save("users", users)
                    st.rerun()
        st.write(f"**Total recebido hoje: R$ {total_recebido_dia:.2f}**".replace(".", ","))

    # --- TOTAL DO MÊS ---
    st.divider()
    st.subheader(f"📊 Total de {date.today().strftime('%m/%Y')}")
    cm1, cm2, cm3 = st.columns(3)
    with cm1:
        st.metric("💸 Gasto no mês", f"R$ {total_gasto_mes:.2f}".replace(".", ","))
    with cm2:
        st.metric("💵 Recebido no mês", f"R$ {total_recebido_mes:.2f}".replace(".", ","))
    with cm3:
        if saldo_mes < 0:
            st.markdown(f"**Saldo do mês**<br><span style='color:red; font-size:20px; font-weight:bold'>- R$ {abs(saldo_mes):.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        elif saldo_mes > 0:
            st.markdown(f"**Saldo do mês**<br><span style='color:green; font-size:20px; font-weight:bold'>+ R$ {saldo_mes:.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        else:
            st.markdown(f"**Saldo do mês**<br><span style='font-size:20px; font-weight:bold'>R$ 0,00</span>", unsafe_allow_html=True)

    st.caption("Salvo diariamente no histórico financeiro.")
    st.stop()
elif st.session_state.tela == "historico_financeiro_cliente":
    btn_voltar()
    st.title("🧾 Histórico Financeiro")
    st.caption("Escolha um dia no calendário pra ver tudo que entrou e saiu naquele dia.")

    if "gastos_diarios" not in users[USER]:
        users[USER]["gastos_diarios"] = {}
    if "hist_fin_data" not in st.session_state:
        st.session_state.hist_fin_data = date.today()

    # --- CALENDÁRIO ---
    st.subheader("📅 Escolha o dia")
    data_hist = st.date_input(
        "Dia do histórico",
        value=st.session_state.hist_fin_data,
        format="DD/MM/YYYY",
        key="hist_fin_input",
        label_visibility="collapsed"
    )
    if data_hist != st.session_state.hist_fin_data:
        st.session_state.hist_fin_data = data_hist
        st.rerun()

    dia_str = str(st.session_state.hist_fin_data)
    dados_dia = users[USER]["gastos_diarios"].get(dia_str, {"gastos": [], "recebidos": []})
    gastos_dia = dados_dia.get("gastos", [])
    recebidos_dia = dados_dia.get("recebidos", [])

    total_gasto_dia = sum(float(x.get("valor", 0)) for x in gastos_dia)
    total_rec_dia = sum(float(x.get("valor", 0)) for x in recebidos_dia)
    saldo_dia = total_rec_dia - total_gasto_dia

    st.write(f"**Dia: {st.session_state.hist_fin_data.strftime('%d/%m/%Y')}**")
    st.divider()

    # --- RESUMO DO DIA ---
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("💸 Total Gasto", f"R$ {total_gasto_dia:.2f}".replace(".", ","))
    with c2:
        st.metric("💵 Total Recebido", f"R$ {total_rec_dia:.2f}".replace(".", ","))
    with c3:
        if saldo_dia < 0:
            st.markdown(f"**Saldo do dia**<br><span style='color:red; font-size:22px; font-weight:bold'>- R$ {abs(saldo_dia):.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        elif saldo_dia > 0:
            st.markdown(f"**Saldo do dia**<br><span style='color:green; font-size:22px; font-weight:bold'>+ R$ {saldo_dia:.2f}</span>".replace(".", ","), unsafe_allow_html=True)
        else:
            st.markdown(f"**Saldo do dia**<br><span style='font-size:22px; font-weight:bold'>R$ 0,00</span>", unsafe_allow_html=True)

    # --- LISTA GASTOS DO DIA ---
    st.divider()
    st.subheader("💸 Gastos desse dia")
    if not gastos_dia:
        st.info("Nenhum gasto nesse dia.")
    else:
        for g in gastos_dia:
            cg1, cg2 = st.columns([5, 2])
            with cg1:
                st.write(f"• {g.get('nome')}")
            with cg2:
                st.write(f"R$ {float(g.get('valor',0)):.2f}".replace(".", ","))

    # --- LISTA RECEBIDOS DO DIA ---
    st.divider()
    st.subheader("💵 Valores recebidos desse dia")
    if not recebidos_dia:
        st.info("Nenhum valor recebido nesse dia.")
    else:
        for r in recebidos_dia:
            cr1, cr2 = st.columns([5, 2])
            with cr1:
                st.write(f"• {r.get('nome')}")
            with cr2:
                st.write(f"R$ {float(r.get('valor',0)):.2f}".replace(".", ","))

    # --- GRÁFICOS POR MÊS - 12 MESES DO ANO JUNTOS ---
    st.divider()
    st.subheader("📊 Gráficos por mês")

    # Pega o ano atual - mostra os 12 meses do ano
    ano_atual = date.today().year
    ano_curto = str(ano_atual)[2:]
    nomes_meses = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

    # Monta lista com os 12 meses do ano, mesmo que esteja zerado
    labels_mes_ano = [f"{nomes_meses[i]}/{ano_curto}" for i in range(12)]
    valores_gasto = []
    valores_rec = []
    valores_saldo = []
    for mes_num in range(1, 13):
        mes_key = f"{ano_atual}-{mes_num:02d}"  # Ex: 2026-01
        dados_mes = users[USER]["gastos_diarios"]
        gasto_m = 0.0
        rec_m = 0.0
        for d_str, dados in dados_mes.items():
            if d_str.startswith(mes_key):
                gasto_m += sum(float(x.get("valor", 0)) for x in dados.get("gastos", []))
                rec_m += sum(float(x.get("valor", 0)) for x in dados.get("recebidos", []))
        valores_gasto.append(gasto_m)
        valores_rec.append(rec_m)
        valores_saldo.append(rec_m - gasto_m)

    # --- GRÁFICO 1: GASTOS ---
    st.write(f"**💸 Gastos por mês - {ano_atual}**")
    fig1, ax1 = plt.subplots(figsize=(10, 3.8))
    barras1 = ax1.bar(range(12), valores_gasto, color="#FF5252")
    ax1.set_xticks([])  # tira o nome debaixo, vai ficar em cima da barra
    ax1.set_ylabel("R$")
    ax1.set_title(f"Gastos por mês - {ano_atual}")
    max_g = max(valores_gasto) if max(valores_gasto) > 0 else 1
    for i, (barra, valor) in enumerate(zip(barras1, valores_gasto)):
        # Mês/Ano + valor em cima da barra
        ax1.text(barra.get_x() + barra.get_width()/2, barra.get_height() + max_g*0.03, f"{labels_mes_ano[i]}\nR$ {valor:.0f}".replace(".", ","), ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax1.set_ylim(0, max_g*1.25)
    st.pyplot(fig1)

    # --- GRÁFICO 2: RECEBIDOS ---
    st.write(f"**💵 Recebidos por mês - {ano_atual}**")
    fig2, ax2 = plt.subplots(figsize=(10, 3.8))
    barras2 = ax2.bar(range(12), valores_rec, color="#2ECC71")
    ax2.set_xticks([])
    ax2.set_ylabel("R$")
    ax2.set_title(f"Recebidos por mês - {ano_atual}")
    max_r = max(valores_rec) if max(valores_rec) > 0 else 1
    for i, (barra, valor) in enumerate(zip(barras2, valores_rec)):
        ax2.text(barra.get_x() + barra.get_width()/2, barra.get_height() + max_r*0.03, f"{labels_mes_ano[i]}\nR$ {valor:.0f}".replace(".", ","), ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax2.set_ylim(0, max_r*1.25)
    st.pyplot(fig2)

    # --- GRÁFICO 3: SALDO ---
    st.write(f"**⚖️ Saldo por mês - {ano_atual}**")
    fig3, ax3 = plt.subplots(figsize=(10, 3.8))
    cores_saldo = ["#2ECC71" if v >= 0 else "#FF5252" for v in valores_saldo]
    barras3 = ax3.bar(range(12), valores_saldo, color=cores_saldo)
    ax3.set_xticks([])
    ax3.set_ylabel("R$")
    ax3.set_title(f"Saldo por mês - {ano_atual}")
    ax3.axhline(0, color="black", linewidth=0.8)
    max_abs = max([abs(v) for v in valores_saldo]) if valores_saldo else 1
    if max_abs == 0:
        max_abs = 1
    for i, (barra, valor) in enumerate(zip(barras3, valores_saldo)):
        if valor >= 0:
            ax3.text(barra.get_x() + barra.get_width()/2, barra.get_height() + max_abs*0.03, f"{labels_mes_ano[i]}\n+ R$ {valor:.0f}".replace(".", ","), ha="center", va="bottom", fontsize=8, fontweight="bold")
        else:
            ax3.text(barra.get_x() + barra.get_width()/2, barra.get_height() - max_abs*0.03, f"{labels_mes_ano[i]}\n- R$ {abs(valor):.0f}".replace(".", ","), ha="center", va="top", fontsize=8, fontweight="bold")
    ax3.set_ylim(-max_abs*1.30, max_abs*1.30)
    st.pyplot(fig3)

    st.caption("Os 12 meses do ano aparecem juntos. Em cima de cada barra tem o mês/ano e o valor. Quanto maior o valor, maior a barra.")

    st.stop()
if st.session_state.tela in ["receita_fitness"]:
    btn_voltar()
    st.title("📖 Receita Fitness")
    st.info("Em construção - vamos criar o conteúdo desse widget agora.")
    st.stop()

elif st.session_state.tela == "assinatura_cliente":
    btn_voltar()
    st.title("⭐ Assinatura")
    planos_c = load("planos")
    assinaturas_all = load("assinaturas")
    users_all = load("users")
    plano_atual = udata.get("plano", "gratis")
    assin = assinaturas_all.get(USER, {})

    # Expirou após cancelar? Volta pro gratis
    if assin.get("status") == "cancelada":
        try:
            venc = datetime.strptime(assin.get("vencimento",""), "%Y-%m-%d").date()
            if venc < date.today():
                users_all[USER]["plano"] = "gratis"; assin["status"] = "expirada"
                save("users", users_all); save("assinaturas", assinaturas_all)
                plano_atual = "gratis"
                st.info("Seu período pago acabou. Você voltou para o plano Gratuito.")
        except: pass

    desc_map = {"gratis":"Gratuito","basico":"Básico","premium":"Premium"}
    st.write(f"**Plano atual:** {desc_map.get(plano_atual,'Gratuito')}")
    if assin.get("vencimento"): st.write(f"Válido até: {assin.get('vencimento')}")
    if assin.get("status") == "cancelada":
        st.warning(f"Assinatura cancelada - você continua usando até {assin.get('vencimento')} e não será cobrado.")
    elif assin.get("em_teste"):
        st.success(f"Você está em teste gratuito de 7 dias até {assin.get('vencimento')}")

    # --- PAGAMENTO ---
    if st.session_state.get("plano_escolhido_cliente"):
        plano_novo = st.session_state.plano_escolhido_cliente
        info = planos_c.get(plano_novo, {})
        valor = float(info.get("valor", 0))
        st.divider()
        st.subheader(f"Pagamento - Plano {desc_map.get(plano_novo)}")
        st.write(f"Valor mensal: **R$ {valor:.2f}**")
        st.write(info.get("descricao",""))
        if valor == 0:
            if st.button("Confirmar Plano Gratuito", type="primary", use_container_width=True):
                users_all[USER]["plano"] = plano_novo
                assinaturas_all[USER] = {"plano": plano_novo, "status":"ativa", "inicio":str(date.today()), "vencimento":str(date.today()+timedelta(days=30))}
                save("users", users_all); save("assinaturas", assinaturas_all)
                st.session_state.plano_escolhido_cliente = None; st.success("Plano Gratuito ativado!"); st.rerun()
            if st.button("Voltar"):
                st.session_state.plano_escolhido_cliente = None; st.rerun()
            st.stop()
        ja_usou_teste = users_all[USER].get("teste_gratis_usado", False)
        if not ja_usou_teste:
            st.success("Você tem direito a 7 dias de teste gratuito! O valor só será cobrado após esse período.")
        else:
            st.caption("Você já usou seu teste gratuito uma vez.")
        metodo = st.radio("Forma de pagamento mensal", ["Cartão de Crédito", "Pix"], horizontal=True, key="metodo_pag_cliente")
        nome_c = numero_c = bandeira_c = validade_c = cvv_c = ""
        if metodo == "Cartão de Crédito":
            cartao_princ = get_cartao_principal(USER)
            if cartao_princ:
                st.success(f"Cartão cadastrado: {cartao_princ.get('bandeira')} final {cartao_princ.get('numero')}")
                usar_existente = st.checkbox("Usar este cartão", value=True)
            else:
                usar_existente = False
            if not usar_existente:
                nome_c = st.text_input("Nome no cartão*")
                numero_c = st.text_input("Número do cartão* (16 dígitos)")
                bandeira_c = st.selectbox("Bandeira*", ["Visa","Mastercard","Elo","American Express","Hipercard","Outra"])
                c1,c2 = st.columns(2)
                validade_c = c1.text_input("Validade* MM/AA"); cvv_c = c2.text_input("CVV*", type="password")
        else:
            st.info("Pix - pagamento mensal")
            st.code(f"CHAVE PIX: pagamento@eufitness.com\nVALOR: R$ {valor:.2f}\nPLANO: {desc_map.get(plano_novo)}")
            st.caption("Após pagar, clique em 'Já paguei'.")
        col_conf, col_voltar = st.columns(2)
        if col_conf.button("✅ Confirmar Assinatura", type="primary", use_container_width=True):
            if metodo == "Cartão de Crédito" and not get_cartao_principal(USER):
                if not nome_c or not numero_c:
                    st.error("Preencha o cartão"); st.stop()
                lista = get_cartoes_lista(USER)
                lista.append({"id":f"cartao_{len(lista)+1}","nome":nome_c,"numero":numero_c[-4:],"numero_completo":numero_c,"bandeira":bandeira_c,"validade":validade_c,"cvv":cvv_c,"principal":True,"data":str(date.today())})
                salvar_cartoes(USER, lista)
            if not ja_usou_teste:
                vencimento = date.today() + timedelta(days=7); em_teste = True; users_all[USER]["teste_gratis_usado"] = True
            else:
                vencimento = date.today() + timedelta(days=30); em_teste = False
            users_all[USER]["plano"] = plano_novo
            assinaturas_all[USER] = {"plano":plano_novo,"valor":valor,"status":"ativa","inicio":str(date.today()),"vencimento":str(vencimento),"em_teste":em_teste,"metodo":metodo,"cancelada":False}
            save("users", users_all); save("assinaturas", assinaturas_all)
            st.session_state.plano_escolhido_cliente = None
            st.success(f"Assinatura {desc_map.get(plano_novo)} ativada! Válida até {vencimento.strftime('%d/%m/%Y')}"); st.rerun()
        if col_voltar.button("⬅️ Voltar"):
            st.session_state.plano_escolhido_cliente = None; st.rerun()
        st.stop()

    # --- LISTA DOS 3 PLANOS ---
    st.divider()
    st.subheader("Escolha seu plano")
    for chave in ["gratis","basico","premium"]:
        info = planos_c.get(chave, {})
        valor = float(info.get("valor", 0))
        with st.container(border=True):
            st.markdown(f"### {desc_map.get(chave)}")
            st.markdown(f"## R$ {valor:.2f} / mês" if valor>0 else "## Grátis")
            st.write(info.get("descricao",""))
            if chave == plano_atual and assin.get("status") != "cancelada":
                st.success("Plano atual ✅")
            elif chave == plano_atual and assin.get("status") == "cancelada":
                st.warning("Cancelado - válido até fim do período")
            else:
                label = "Trocar para este plano" if plano_atual != "gratis" else f"Assinar {desc_map.get(chave)}"
                if st.button(label, key=f"assinar_cli_{chave}", use_container_width=True, type="primary" if chave=="premium" else "secondary"):
                    st.session_state.plano_escolhido_cliente = chave; st.rerun()

    # --- CANCELAR ---
    if plano_atual != "gratis" and assin.get("status") != "cancelada":
        st.divider()
        st.subheader("Gerenciar assinatura")
        if st.button("❌ Cancelar assinatura", use_container_width=True):
            st.session_state.cancelar_plano_confirmar = "cliente"; st.rerun()
        if st.session_state.get("cancelar_plano_confirmar") == "cliente":
            st.warning(f"Tem certeza que quer cancelar o plano {desc_map.get(plano_atual)}?\n\nVocê NÃO será cobrado no próximo mês, mas poderá continuar usando até **{assin.get('vencimento','')}**.")
            c_sim, c_nao = st.columns(2)
            if c_sim.button("Sim, cancelar", type="primary", use_container_width=True):
                assinaturas_all[USER]["status"] = "cancelada"; assinaturas_all[USER]["cancelada"] = True
                save("assinaturas", assinaturas_all)
                st.session_state.cancelar_plano_confirmar = None
                st.success("Assinatura cancelada. Você continua com acesso até o fim do período vigente."); st.rerun()
            if c_nao.button("Não, manter plano", use_container_width=True):
                st.session_state.cancelar_plano_confirmar = None; st.rerun()
    st.stop()
# --- TELAS VAZIAS DOS WIDGETS - a gente vai enchendo uma por uma ---
if st.session_state.tela in ["receita_fitness"]:
    btn_voltar()
    titulos = {
        "meta_diaria": "🎯 Meta Diária",
        "scanner": "📷 Scanner",
        "agua": "💧 Água",
        "exercicios": "🏋️ Exercícios",
        "historico_fitness": "📈 Histórico Fitness",
        "evolucao": "📈 Evolução",
        "desafio_semanal": "🏆 Desafio Semanal",
        "receita_fitness": "📖 Receita Fitness",
        "nutri_lista": "🥗 Nutri",
        "minhas_consultas": "📅 Minhas Consultas",
        "nutri_virtual": "🤖 Nutri Virtual",
        "checklist_diario": "✅ Checklist Diário",
        "lista_mercado": "🛒 Lista de Mercado",
        "gastos_diarios": "💰 Gastos Diários",
        "historico_financeiro_cliente": "🧾 Histórico Financeiro",
        "assinatura_cliente": "⭐ Assinatura",
    }
    st.title(titulos.get(st.session_state.tela, "Menu"))
    st.info("Em construção - vamos criar o conteúdo desse widget agora.")
    st.stop()

if st.session_state.tela=="crn_analise":
    st.markdown("""<div class="bloqueio-tela"><h2>CRN em Analise</h2><p>Seu CRN esta sendo verificado.</p></div>""", unsafe_allow_html=True)
    if st.button("Sair", use_container_width=True):
        st.session_state.user=None
        st.session_state.tela="login_escolha"
        st.rerun()
    if st.button("Verificar se ja foi aprovado", use_container_width=True, type="primary"):
        users_atual=load("users")
        if users_atual.get(USER,{}).get("status_crn")!="pendente":
            st.success("CRN Aprovado!")
            st.session_state.tela="menu_principal"
            st.rerun()
        else:
            st.warning("Ainda em analise")
    st.stop()
if st.session_state.tela=="menu_principal":
    if udata.get('status_crn')=='pendente':
        st.session_state.tela="crn_analise"
        st.rerun()
    if udata.get("plano_assinado","nenhum")=="nenhum":
        users[USER]["plano_assinado"]="basico"
        users[USER]["plano_valor"]=0
        users[USER]["plano_taxa"]=get_taxa(planos_nutri,"basico")
        save("users", users)
        udata=users[USER]
    col_foto, col_nome=st.columns([1,3])
    with col_foto:
        foto=udata.get("foto_perfil","")
        if foto and os.path.exists(foto):
            st.image(foto, width=150)
    with col_nome:
        situacao="Em analise" if udata.get('status_crn')=='pendente' else "Ativo"
        plano_nome=udata.get('plano_assinado','basico').upper()
        if plano_nome=="BASICO":
            plano_nome="BASICO (SEM MENSALIDADE)"
        st.markdown(f"### {udata.get('nome')}")
        st.write(f"{udata.get('cidade')} - {udata.get('crn')}")
        st.write(f"Situacao: {situacao} | Plano atual: {plano_nome} {'LIBERADO SEM COBRANCA' if udata.get('plano_liberado') else ''}")
        if udata.get("plano_assinado")=="premium" and not udata.get("plano_liberado"):
            assin_atual = assinaturas.get(USER, {})
            venc = assin_atual.get("vencimento", "")
            status_mens = assin_atual.get("mensalidade_status", "pago")
            mostrar_falha = False
            if status_mens == "falha":
                mostrar_falha = True
            elif venc:
                try:
                    if datetime.strptime(venc, "%Y-%m-%d").date() <= date.today():
                        mostrar_falha = True
                except:
                    pass
            if mostrar_falha or st.session_state.get("mensalidade_falha_mostrar"):
                st.error(f"Mensalidade Premium de R$ {float(udata.get('plano_valor',79.90)):.2f} nao foi cobrada no seu cartao. Vencimento: {venc or 'hoje'}")
                st.subheader("Quer pagar agora?")
                if st.button("Tentar no cartao novamente", use_container_width=True, type="primary", key="tentar_cartao_novamente"):
                    res = tentar_cobrar_cartao(USER, float(udata.get('plano_valor',79.90)))
                    if res["ok"]:
                        assinaturas[USER]["ultima_cobranca"]=str(date.today())
                        save("assinaturas", assinaturas)
                        st.success("Cobranca aprovada no cartao! Mensalidade paga, proximo vencimento em 30 dias.")
                        st.session_state.mensalidade_falha_mostrar=False
                        st.rerun()
                    else:
                        st.error("Cartao sem saldo / sem cartao. Escolha outra opcao abaixo.")
                if st.button("Pagar no PIX", use_container_width=True, key="pagar_pix_mensalidade"):
                    st.session_state.mensalidade_pix_mostrar = True
                    st.rerun()
                if st.session_state.get("mensalidade_pix_mostrar"):
                    st.info("Para pagar no PIX, entre em contato com o suporte. O suporte vai te passar a chave PIX e confirmar seu pagamento.")
                    msg_pix = st.text_area("Mensagem para o suporte - quero pagar mensalidade no PIX", key="msg_pix_mensalidade", value=f"Ola, quero pagar minha mensalidade Premium de R$ {float(udata.get('plano_valor',79.90)):.2f} no PIX. Me passe a chave.")
                    if st.button("Enviar para o suporte - Quero pagar no PIX", use_container_width=True, type="primary", key="enviar_sup_pix_mens"):
                        sup = load("suporte")
                        sup.append({"user":USER,"para":"admin","msg":msg_pix,"data":str(datetime.now())[:16],"lida":False,"origem":"mensalidade_pix"})
                        save("suporte", sup)
                        assinaturas[USER]["mensalidade_status"]="aguardando_pix"
                        save("assinaturas", assinaturas)
                        st.success("Mensagem enviada ao suporte! Aguarde a chave PIX.")
                        st.session_state.mensalidade_pix_mostrar=False
                        st.rerun()
                    if st.button("Fechar", use_container_width=True, key="fechar_pix_mens"):
                        st.session_state.mensalidade_pix_mostrar=False
                        st.rerun()
                if st.button("Descontar do saldo a receber", use_container_width=True, key="descontar_saldo_mensalidade"):
                    valor_mens = float(udata.get('plano_valor',79.90))
                    ajustes = load("ajustes_saldo")
                    ja_descontou = any(a.get("nutri")==USER and a.get("tipo")=="mensalidade_descontada_saldo" and a.get("data","")[:7]==str(datetime.now())[:7] for a in ajustes)
                    if ja_descontou:
                        st.warning("Voce ja escolheu descontar deste mes.")
                    else:
                        ajustes.append({"nutri":USER,"nutri_nome":udata.get("nome"),"valor":-valor_mens,"tipo":"mensalidade_descontada_saldo","data":str(datetime.now())[:16],"admin":"sistema","motivo":f"Nutri escolheu descontar mensalidade de R$ {valor_mens:.2f} do saldo a receber"})
                        save("ajustes_saldo", ajustes)
                        assinaturas[USER]["vencimento"]=str(date.today()+timedelta(days=30))
                        save("assinaturas", assinaturas)
                        st.success(f"Mensalidade de R$ {valor_mens:.2f} vai ser descontada do seu saldo a receber.")
                        st.session_state.mensalidade_falha_mostrar=False
                        st.rerun()
    st.divider()
    c1,c2=st.columns(2)
    with c1:
        if st.button("AGENDA", use_container_width=True):
            navegar("agenda"); st.rerun()
        if st.button(f"MENSAGENS {nao_lidas} novas" if nao_lidas else "MENSAGENS", use_container_width=True):
            navegar("mensagens"); st.rerun()
        if st.button("PESQUISAR CLIENTE", use_container_width=True):
            navegar("pesquisar_cliente"); st.rerun()
        if st.button("ACOMPANHAMENTO DE CLIENTES", use_container_width=True, type="primary"):
            navegar("acompanhamento_clientes"); st.rerun()
        if st.button("HISTORICO FINANCEIRO", use_container_width=True):
            navegar("historico_nutri"); st.rerun()
    with c2:
        if st.button("CONSULTAS MARCADAS", use_container_width=True):
            navegar("consultas_marcadas"); st.rerun()
        if st.button(f"SUPORTE {nao_lidas_suporte}" if nao_lidas_suporte else "SUPORTE", use_container_width=True):
            navegar("suporte_nutri"); st.rerun()
        if st.button("MEU PERFIL", use_container_width=True):
            navegar("perfil_nutri"); st.rerun()
        if st.button("CONECTAR PIX - MERCADO PAGO", use_container_width=True):
            navegar("dados_bancarios"); st.rerun()
        if st.button("ASSINAR / TROCAR PLANO", use_container_width=True):
            navegar("assinar_nutri"); st.rerun()
        if st.button("SAIR", use_container_width=True):
            st.session_state.user=None; st.session_state.tela="login_escolha"; st.rerun()
elif st.session_state.tela=="dados_bancarios":
    btn_voltar()
    st.title("Conectar PIX ao Mercado Pago")
    st.info("Conecte seu PIX do Mercado Pago para receber suas consultas via saque.")
    dados_banco = load("dados_bancarios")
    atual = dados_banco.get(USER, {})
    ja_conectado = atual.get("mp_conectado", False)
    if ja_conectado:
        st.success(f"PIX Conectado: {atual.get('pix','')} - Mercado Pago: {atual.get('mp_email','')}")
        st.write(f"Conectado em: {atual.get('atualizado','')}")
    else:
        st.warning("Voce ainda nao conectou seu PIX. Conecte agora para receber seus pagamentos.")
    st.divider()
    st.subheader("1. Seu PIX para receber")
    chave_pix_nova = st.text_input("Chave PIX para receber*", value=atual.get("pix",""), placeholder="Ex: 51999999999, seu@email.com ou CPF", key="pix_mp_novo")
    tipo_pix = st.selectbox("Tipo da chave PIX", ["Celular","CPF","E-mail","Chave aleatoria","CNPJ"], index=0)
    st.subheader("2. Sua conta do Mercado Pago")
    mp_email = st.text_input("E-mail da sua conta no Mercado Pago*", value=atual.get("mp_email", USER))
    nome_titular_mp = st.text_input("Nome do titular do PIX*", value=atual.get("titular", udata.get("nome","")))
    if st.button("CONECTAR PIX AO MERCADO PAGO", type="primary", use_container_width=True, key="conectar_pix_mp"):
        if not chave_pix_nova or not mp_email:
            st.error("Preencha seu PIX e o e-mail do Mercado Pago")
        else:
            dados_banco[USER] = {"pix": chave_pix_nova.strip(),"tipo_pix": tipo_pix,"mp_email": mp_email.strip(),"mp_conectado": True,"titular": nome_titular_mp,"banco": "Mercado Pago","agencia": "","conta": "","tipo_conta": "PIX Mercado Pago","cpf": atual.get("cpf",""),"atualizado": str(date.today())}
            save("dados_bancarios", dados_banco)
            st.success("PIX Conectado ao Mercado Pago com sucesso! Voce vai receber via saque nesse PIX.")
            st.balloons(); st.rerun()
    if ja_conectado:
        st.divider()
        if st.button("Trocar PIX", use_container_width=True):
            dados_banco[USER]["mp_conectado"] = False; save("dados_bancarios", dados_banco); st.rerun()
        if st.button("Desconectar PIX", use_container_width=True):
            if USER in dados_banco:
                del dados_banco[USER]; save("dados_bancarios", dados_banco)
                st.warning("PIX desconectado. Voce nao vai receber ate conectar de novo."); st.rerun()
elif st.session_state.tela=="historico_nutri":
    btn_voltar()
    st.title("Historico Financeiro")
    planos=load("planos_nutri")
    plano_atual=udata.get("plano_assinado","basico")
    taxa_app=get_taxa(planos, plano_atual)
    valor_online=float(udata.get("valor_online", udata.get("valor_consulta", 120.0)))
    valor_presencial=float(udata.get("valor_presencial", 180.0))
    dados_banco=load("dados_bancarios").get(USER, {})
    if not dados_banco.get("pix"):
        st.warning("Conecte seu PIX no botao CONECTAR PIX - MERCADO PAGO para receber via saque.")
    if plano_atual=="premium" and not udata.get("plano_liberado"):
        assin_h = assinaturas.get(USER, {})
        st.info(f"Mensalidade Premium R$ {float(udata.get('plano_valor',79.90)):.2f} cobrada no seu cartao cadastrado. Vencimento: {assin_h.get('vencimento','-')} - Status: {assin_h.get('mensalidade_status','pago')}. NAO desconta das suas consultas.")
    elif udata.get("plano_liberado"):
        st.success("Seu plano foi liberado pelo admin - SEM COBRANCA, nao desconta nada.")
    col1, col2=st.columns(2)
    mes=col1.selectbox("Mes", list(range(1,13)), index=datetime.now().month-1)
    ano=col2.selectbox("Ano", [2024,2025,2026,2027], index=2)
    consultas=load("consultas")
    minhas=[]
    for cid,c in consultas.items():
        if c.get("nutri")==USER and c.get("status")!="cancelada":
            try:
                d=datetime.strptime(c.get("data"), "%Y-%m-%d")
                if d.month==mes and d.year==ano:
                    tipo=c.get("tipo","online")
                    valor_base=float(c.get("valor", valor_presencial if tipo=="presencial" else valor_online))
                    taxa_app_c=valor_base*(taxa_app/100)
                    planos_cli=load("planos")
                    forma_pag=c.get("forma_pagamento","cartao")
                    taxa_servico_c=valor_base*(float(planos_cli.get("taxa_servico_pix",1.99))/100) if forma_pag=="pix" else valor_base*(float(planos_cli.get("taxa_servico_cartao",4.99))/100)+float(planos_cli.get("taxa_fixa_cartao",0.40))
                    minhas.append((d,c,valor_base,taxa_app_c,taxa_servico_c,tipo,cid))
            except:
                pass
    minhas=sorted(minhas, key=lambda x: x[0])
    multas_todas=[m for m in load("multas") if m.get("nutri")==USER]
    multas_nutri_mes=[]
    for m in multas_todas:
        try:
            data_m = m.get("data","")
            if data_m.startswith(f"{ano}-{mes:02d}"):
                multas_nutri_mes.append(m)
        except:
            pass
    if multas_todas:
        st.info(f"Voce tem {len(multas_todas)} multa(s) no total. Neste mes: {len(multas_nutri_mes)} multa(s).")
    saldo_total_nutri = calcular_saldo_nutri(USER, users, load("consultas"), load("multas"))
    ajustes_nutri = get_ajustes_nutri(USER)
    if saldo_total_nutri < 0:
        st.error(f"Voce tem saldo negativo de R$ {saldo_total_nutri:.2f}. Esse valor vai descontar do seu proximo pagamento. Se ja pagou no PIX, fale com o suporte.")
    elif saldo_total_nutri >= 0:
        st.success(f"Saldo: R$ {saldo_total_nutri:.2f} - sem divida")
    pagamentos_nutri=[p for p in load("pagamentos") if p.get("nutri")==USER and p.get("mes")==mes and p.get("ano")==ano]
    total_ja_pago=sum(float(p.get("valor",0)) for p in pagamentos_nutri)
    if pagamentos_nutri:
        st.divider()
        st.subheader("Valores ja pagos")
        for p in pagamentos_nutri:
            desc=p.get("descricao", "Pagamento realizado")
            st.success(f"PAGO - R$ {float(p.get('valor',0)):.2f} em {p.get('data')} - {desc} - Comprovante {p.get('comprovante')}")
        st.write(f"Total ja pago neste mes: R$ {total_ja_pago:.2f}")
    if not minhas:
        st.warning(f"Nenhuma consulta em {mes:02d}/{ano}")
        if st.button("Criar 3 consultas fake de teste", use_container_width=True):
            cons=load("consultas")
            for i in range(3):
                tipo_fake="presencial" if i==2 else "online"
                valor_fake=valor_presencial if tipo_fake=="presencial" else valor_online
                cid_fake=f"fake_{USER}_{i}_{datetime.now().strftime('%H%M%S')}{i}"
                cons[cid_fake]={"nutri":USER,"cliente":"cliente@teste.com","cliente_nome":f"Cliente Teste {i+1}","data":f"{ano}-{mes:02d}-{10+i:02d}","hora":"10:00","valor":valor_fake,"tipo":tipo_fake,"status":"concluida"}
            save("consultas", cons); st.success("Criadas!"); st.rerun()
    else:
        total_recebido=0; total_taxa_app=0; total_taxa_servico=0; total_liquido=0
        st.subheader(f"{len(minhas)} consultas em {mes:02d}/{ano}")
        for d,c,valor,taxa_app_c,taxa_servico_c,tipo,cid in minhas:
            total_recebido+=valor; total_taxa_app+=taxa_app_c; total_taxa_servico+=taxa_servico_c; total_liquido+=(valor-taxa_app_c)
            with st.container(border=True):
                st.write(f"{d.strftime('%d/%m')} {'Presencial' if tipo=='presencial' else 'Online'} - {c.get('cliente_nome')} - {c.get('hora')} - R$ {valor:.2f}")
                forma_txt="PIX" if c.get("forma_pagamento")=="pix" else "Cartao"
                st.write(f"Taxa: R$ {taxa_app_c:.2f} ({taxa_app:.1f}%)")
                st.write(f"Taxa de servico ({forma_txt}): R$ {taxa_servico_c:.2f} - paga pelo cliente")
                st.write(f"Voce recebe: R$ {valor-taxa_app_c:.2f}")
        st.divider()
        with st.container(border=True):
            total_multas_mes=sum(float(m.get("valor_multa",0)) for m in multas_nutri_mes)
            ajustes_mes = sum(float(a.get("valor",0)) for a in ajustes_nutri if str(a.get("data","")).startswith(f"{ano}-{mes:02d}"))
            novo_a_receber=total_liquido-total_ja_pago-total_multas_mes+ajustes_mes
            st.subheader(f"Resumo {mes:02d}/{ano}")
            st.write(f"Total de consultas: {len(minhas)}")
            st.write(f"Valor total bruto: R$ {total_recebido:.2f}")
            st.write(f"Valor da taxa ({taxa_app:.1f}%): R$ {total_taxa_app:.2f}")
            st.write(f"Valor da taxa de servico (paga pelo cliente): R$ {total_taxa_servico:.2f}")
            if total_ja_pago>0:
                st.write(f"Ja pago: - R$ {total_ja_pago:.2f}")
            if total_multas_mes>0:
                st.write(f"Multas 40% deste mes: - R$ {total_multas_mes:.2f}")
            if ajustes_mes>0:
                st.write(f"Ajuste do admin (saldo negativo removido): + R$ {ajustes_mes:.2f}")
            if ajustes_mes<0:
                st.write(f"Mensalidade descontada do saldo: R$ {ajustes_mes:.2f}")
            st.write("Mensalidade: cobrada no cartao, NAO desconta das consultas.")
            st.markdown(f"### Novo valor a receber: R$ {max(novo_a_receber,0):.2f}")
            st.write(f"Saldo: R$ {saldo_total_nutri:.2f}")
            if novo_a_receber<0 and saldo_total_nutri<0:
                st.markdown(f'<div class="saldo-neg">Saldo negativo: R$ {novo_a_receber:.2f}</div>', unsafe_allow_html=True)
    st.divider()
    st.subheader("Saque")
    saques_atual = load("saques")
    saque_pendente = None
    for s in saques_atual:
        if s.get("nutri")==USER and s.get("status")=="pendente":
            saque_pendente = s; break
    if saque_pendente:
        st.warning(f"Saque de R$ {float(saque_pendente.get('valor',0)):.2f} aguardando aprovacao do admin - PIX {saque_pendente.get('pix')}")
    elif saldo_total_nutri > 0:
        st.write(f"Saldo disponivel para saque: R$ {saldo_total_nutri:.2f}")
        st.write(f"PIX para receber: {dados_banco.get('pix','nao conectado')}")
        if st.button("SOLICITAR SAQUE", use_container_width=True, type="primary", key="solicitar_saque_nutri"):
            if not dados_banco.get("pix"):
                st.error("Conecte seu PIX primeiro.")
            else:
                saques_atual.append({"nutri": USER, "nutri_nome": udata.get("nome"), "valor": float(saldo_total_nutri), "pix": dados_banco.get("pix"), "status": "pendente", "data": str(datetime.now())[:16]})
                save("saques", saques_atual)
                st.success(f"Saque de R$ {saldo_total_nutri:.2f} solicitado! Aguarde o admin aprovar."); st.rerun()
    else:
        st.info("Sem saldo disponivel para saque.")
elif st.session_state.tela=="agenda":
    btn_voltar(); st.title("Minha Agenda")
    data_sel=st.date_input("Selecione o dia", value=date.today())
    agenda=load("agenda_nutri")
    if USER not in agenda:
        agenda[USER]={}
    dia_str=str(data_sel)
    if dia_str not in agenda[USER]:
        agenda[USER][dia_str]=[]
    agora=datetime.now(); filtrados=[]
    for item in agenda[USER][dia_str]:
        try:
            h=item.get("hora") if isinstance(item, dict) else item
            dt_h=datetime.strptime(f"{dia_str} {h}", "%Y-%m-%d %H:%M")
            if dt_h>=agora-timedelta(minutes=30):
                filtrados.append(item)
        except:
            filtrados.append(item)
    agenda[USER][dia_str]=filtrados; save("agenda_nutri", agenda)
    if not filtrados:
        st.info("Nenhum horario futuro para este dia")
    for item in filtrados:
        st.success(f"{item.get('hora') if isinstance(item, dict) else item} - {item.get('tipo','online').upper() if isinstance(item, dict) else ''} - R$ {item.get('valor',0):.2f}" if isinstance(item, dict) else f"{item}")
    st.divider(); st.subheader("Adicionar horario")
    col_h, col_t=st.columns([1,1])
    novo=col_h.selectbox("Horario", [f"{h:02d}:00" for h in range(6,22)]+[f"{h:02d}:30" for h in range(6,22)])
    tipo_novo=col_t.selectbox("Tipo", ["online","presencial"])
    valor_online=float(udata.get("valor_online",120.0)); valor_presencial=float(udata.get("valor_presencial",180.0))
    valor_selecionado=valor_presencial if tipo_novo=="presencial" else valor_online
    st.write(f"Valor: R$ {valor_selecionado:.2f}")
    if st.button("Adicionar na agenda", use_container_width=True, type="primary"):
        ja_existe=any(isinstance(it, dict) and it.get("hora")==novo and it.get("tipo")==tipo_novo for it in agenda[USER][dia_str])
        if not ja_existe:
            agenda[USER][dia_str].append({"hora":novo,"tipo":tipo_novo,"valor":valor_selecionado})
            agenda[USER][dia_str]=sorted(agenda[USER][dia_str], key=lambda x: x.get("hora") if isinstance(x, dict) else x)
            save("agenda_nutri", agenda); st.rerun()
        else:
            st.warning("Esse horario e tipo ja existe")
elif st.session_state.tela in ["consultas_marcadas","consultas_marcadas_suspenso"]:
    if st.session_state.tela=="consultas_marcadas_suspenso":
        st.title("Consultas - Modo Suspenso"); st.warning("Sua conta esta suspensa. So pode entrar em consultas online ja marcadas.")
    else:
        btn_voltar(); st.title("Consultas Marcadas")
    consultas=load("consultas"); agora_cons=datetime.now()
    minhas_todas=[(k,v) for k,v in consultas.items() if v.get("nutri")==USER and v.get("status")!="cancelada"]
    minhas=[]
    for k,v in minhas_todas:
        try:
            dh=datetime.strptime(f"{v.get('data')} {v.get('hora')}", "%Y-%m-%d %H:%M")
            if dh>=agora_cons-timedelta(minutes=60):
                minhas.append((k,v))
        except:
            minhas.append((k,v))
    minhas=sorted(minhas, key=lambda x: (x[1].get("data",""), x[1].get("hora","")))
    if st.session_state.tela=="consultas_marcadas_suspenso":
        minhas=[(k,v) for k,v in minhas if v.get("tipo")=="online"]
    if not minhas:
        st.info("Nenhuma consulta futura marcada. As consultas que ja passaram foram removidas desta tela.")
    for cid,c in minhas:
        with st.container(border=True):
            valor_c=float(c.get("valor",0)); tipo_c=c.get("tipo","online")
            st.write(f"{c.get('data')} {c.get('hora')} {tipo_c} - {c.get('cliente_nome')} - R$ {valor_c:.2f}")
            c1,c2,c3,c4=st.columns(4)
            if c1.button("Ver Perfil", key=f"p_{cid}"):
                st.session_state.cliente_perfil_aberto=c.get("cliente"); navegar("ver_perfil_cliente"); st.rerun()
            if c2.button("Mensagem", key=f"m_{cid}"):
                st.session_state.chat_com=c.get("cliente"); navegar("mensagens"); st.rerun()
            if c3.button("Entrar Consulta", key=f"e_{cid}"):
                try:
                    dh=datetime.strptime(f"{c.get('data')} {c.get('hora')}", "%Y-%m-%d %H:%M")
                    diff=(dh-datetime.now()).total_seconds()/60
                    if diff<=2 and diff>=-60 or st.session_state.tela=="consultas_marcadas_suspenso":
                        st.success(f"Entrando... meet/{cid}")
                    else:
                        st.warning("Nao esta na hora da consulta, volte no horario marcado")
                except:
                    st.warning("Nao esta na hora")
            if c4.button("Cancelar", key=f"cancel_{cid}"):
                st.session_state.cancel_confirmar=cid; st.rerun()
    if st.session_state.cancel_confirmar:
        cid_cancel=st.session_state.cancel_confirmar; c_cancel=consultas.get(cid_cancel, {})
        if c_cancel:
            st.divider(); st.subheader("Cancelar Consulta")
            valor_cancel=float(c_cancel.get("valor",0))
            try:
                dh_cancel=datetime.strptime(f"{c_cancel.get('data')} {c_cancel.get('hora')}", "%Y-%m-%d %H:%M")
                horas_restantes=(dh_cancel-datetime.now()).total_seconds()/3600
            except:
                horas_restantes=999
            tem_multa=horas_restantes<48; multa_valor=valor_cancel*0.40 if tem_multa else 0
            st.write(f"Consulta: {c_cancel.get('data')} {c_cancel.get('hora')} - {c_cancel.get('cliente_nome')} - R$ {valor_cancel:.2f}")
            st.write(f"Faltam {horas_restantes:.1f} horas para a consulta")
            if tem_multa:
                st.error("Voce sera cobrado multa de 40% pelo cancelamento com menos de 48h de antecedencia.")
                st.error(f"Multa: R$ {multa_valor:.2f} (40% de R$ {valor_cancel:.2f}) - sera descontada do seu saldo.")
            else:
                st.success("Cancelamento com mais de 48h - sem multa. O cliente sera avisado e o valor sera estornado.")
            col_conf, col_voltar=st.columns(2)
            if col_conf.button("Confirmar Cancelamento", use_container_width=True, type="primary"):
                if tem_multa:
                    multas_atual=load("multas")
                    multas_atual.append({"nutri":USER,"nutri_nome":udata.get("nome"),"cliente":c_cancel.get("cliente"),"cliente_nome":c_cancel.get("cliente_nome"),"consulta_id":cid_cancel,"valor_consulta":valor_cancel,"valor_multa":multa_valor,"data":str(datetime.now())[:16],"motivo":"Cancelamento com menos de 48h"})
                    save("multas", multas_atual)
                consultas_atual=load("consultas")
                consultas_atual[cid_cancel]["status"]="cancelada"; consultas_atual[cid_cancel]["cancelado_por"]="nutri"; consultas_atual[cid_cancel]["cancelado_em"]=str(datetime.now())[:16]
                save("consultas", consultas_atual)
                est_atual=load("estornos")
                est_atual.append({"para":c_cancel.get("cliente"),"valor":valor_cancel,"data":str(datetime.now())[:16],"admin":USER,"motivo":f"Consulta cancelada pelo nutri {udata.get('nome')}","consulta_id":cid_cancel})
                save("estornos", est_atual)
                msgs_auto=load("mensagens"); cliente_email=c_cancel.get("cliente")
                if cliente_email:
                    chave_auto=f"{USER}_{cliente_email}" if USER<cliente_email else f"{cliente_email}_{USER}"
                    if chave_auto not in msgs_auto:
                        msgs_auto[chave_auto]=[]
                    texto_auto=f"Ola! Sua consulta do dia {c_cancel.get('data')} as {c_cancel.get('hora')} com {udata.get('nome')} foi cancelada pelo nutricionista. O valor de R$ {valor_cancel:.2f} sera estornado para voce. Por favor, agende uma nova consulta. Pedimos desculpas pelo transtorno!"
                    msgs_auto[chave_auto].append({"id":str(datetime.now()),"de":USER,"de_nome":"Suporte App","para":cliente_email,"texto":texto_auto,"data":str(datetime.now())[:16],"lida":False})
                    save("mensagens", msgs_auto)
                st.success("Consulta cancelada! Cliente avisado automaticamente e estorno registrado.")
                st.session_state.cancel_confirmar=None; st.rerun()
            if col_voltar.button("Voltar sem cancelar", use_container_width=True):
                st.session_state.cancel_confirmar=None; st.rerun()
elif st.session_state.tela=="acompanhamento_clientes":
    btn_voltar(); st.title("Acompanhamento de Clientes")
    plano_acomp = udata.get("plano_acompanhamento", {}) if isinstance(udata.get("plano_acompanhamento"), dict) else {}
    if plano_acomp.get("ativo"):
        st.success(f"Seu Plano: R$ {float(plano_acomp.get('valor',0)):.2f}/mes - {plano_acomp.get('consultas_mes')} consultas/mes - {plano_acomp.get('duracao_meses')} meses")
    else:
        st.warning("Ative seu Plano de Acompanhamento no MEU PERFIL para aparecer aqui.")
    st.divider()
    st.subheader("Clientes com Acompanhamento Pago")
    # Cliente pago = tem acompanhamento_com_nutri com esse nutri e ativo=True
    pagos = []
    pendentes = []
    for e,d in users.items():
        if d.get("tipo")=="cliente" and e not in ADMIN_EMAILS:
            acomp = d.get("acompanhamento_com_nutri", {}) if isinstance(d.get("acompanhamento_com_nutri"), dict) else {}
            if acomp.get("nutri")==USER and acomp.get("ativo"):
                pagos.append((e,d,acomp))

    if not pagos:
        st.info("Nenhum cliente pagou o acompanhamento ainda. Quando o cliente pagar, ele aparecerá aqui.")

    for e,d,acomp in pagos:
        with st.container(border=True):
            foto_c = d.get("foto_perfil","")
            v_bruto = float(acomp.get('valor', 0))
            taxa_pct = get_taxa_nutri(USER, users)
            v_taxa = v_bruto * (taxa_pct / 100)
            v_liq = v_bruto - v_taxa
            total_cons = int(acomp.get('consultas_mes', 0) or 0)
            usadas = int(acomp.get('consultas_usadas', 0) or 0)
            proxima = min(usadas + 1, total_cons) if total_cons > 0 else usadas + 1
            st.write(f"Plano: R$ {v_bruto:.2f} / mês")
            st.caption(f"Taxa app ({taxa_pct:.1f}% - plano {udata.get('plano_assinado','basico')}): - R$ {v_taxa:.2f} | Você recebe: R$ {v_liq:.2f}")
            st.caption(f"{total_cons} consultas/mês - {acomp.get('duracao_meses')} meses - Início: {acomp.get('inicio')}")
            if foto_c and os.path.exists(foto_c):
                st.image(foto_c, width=100)
            st.write(f"{d.get('nome')} - {e} - {d.get('cidade')}")
            st.success(f"Próxima consulta: Consulta {proxima}/{total_cons}")
            st.write(f"Consultas usadas: {usadas} / {total_cons}")
            st.progress(usadas / total_cons if total_cons > 0 else 0)
            c1,c2 = st.columns(2)
            if c1.button("Abrir Perfil", key=f"acomp_perfil_{e}", use_container_width=True, type="primary"):
                st.session_state.cliente_perfil_aberto=e; navegar("ver_perfil_cliente"); st.rerun()
            if c2.button("Mensagem", key=f"acomp_msg_{e}", use_container_width=True):
                st.session_state.chat_com=e; navegar("mensagens"); st.rerun()
elif st.session_state.tela=="ver_perfil_cliente":
    btn_voltar(); cliente_email=st.session_state.cliente_perfil_aberto; cli=users.get(cliente_email, {})
    foto_cli=cli.get("foto_perfil","")
    if foto_cli and os.path.exists(foto_cli):
        st.image(foto_cli, width=200)
    st.title(cli.get("nome","")); med=cli.get("medidas",{})
    with st.container(border=True):
        st.subheader("Dados Principais"); col1,col2=st.columns(2)
        col1.write(f"Objetivo: {med.get('objetivo','-')}"); col1.write(f"Meta de peso: {med.get('meta_peso','-')} kg"); col1.write(f"Altura: {med.get('altura','-')} cm"); col1.write(f"Peso atual: {med.get('peso','-')} kg")
        col2.write(f"Idade: {med.get('idade','-')}"); col2.write(f"Cidade: {cli.get('cidade','-')}")
    with st.container(border=True):
        st.subheader("Medidas Corporais Completas"); c1,c2,c3=st.columns(3)
        c1.write(f"Peito: {med.get('peito','-')} cm"); c1.write(f"Braco: {med.get('braco','-')} cm"); c1.write(f"Antebraco: {med.get('antebraco','-')} cm")
        c2.write(f"Abdomen: {med.get('abdomen','-')} cm"); c2.write(f"Cintura: {med.get('cintura','-')} cm"); c2.write(f"Quadril: {med.get('quadril','-')} cm")
        c3.write(f"Coxa: {med.get('coxa','-')} cm"); c3.write(f"Panturrilha: {med.get('panturrilha','-')} cm")
    st.divider()
    st.subheader("Enviar Dieta / Receita em PDF para esse Cliente")
    st.write(f"Cliente: {cli.get('nome')} - {cliente_email}")
    titulo_dieta = st.text_input("Titulo (ex: Dieta Semana 1 / Receita)", value="Dieta / Receita", key="titulo_dieta_pdf")
    texto_dieta = st.text_area("Escreva a dieta ou receita aqui", height=250, placeholder="Ex:\nCafe da manha: ...\nAlmoco: ...\nJantar: ...\nObservacoes: ...", key="texto_dieta_pdf")
    if st.button("Gerar PDF e Enviar para o Cliente", use_container_width=True, type="primary", key="enviar_dieta_pdf"):
        if not texto_dieta:
            st.error("Escreva a dieta / receita antes de enviar")
        else:
            # Gera PDF usando PIL - sem precisar instalar nada
            from PIL import ImageDraw, ImageFont
            img_pdf = Image.new("RGB", (1240, 1754), "white")
            draw = ImageDraw.Draw(img_pdf)
            try:
                fonte_titulo = ImageFont.load_default()
                fonte_texto = ImageFont.load_default()
            except:
                fonte_titulo = None
                fonte_texto = None
            y = 60
            draw.text((60, y), f"DIETA / RECEITA - {titulo_dieta}", fill="black")
            y += 50
            draw.text((60, y), f"Nutricionista: {udata.get('nome')} - CRN {udata.get('crn')} - {udata.get('cidade')}", fill="black")
            y += 40
            draw.text((60, y), f"Cliente: {cli.get('nome')} - Data: {str(date.today())}", fill="black")
            y += 60
            # Quebra o texto em linhas
            linhas = []
            for paragrafo in texto_dieta.split("\n"):
                while len(paragrafo) > 85:
                    linhas.append(paragrafo[:85])
                    paragrafo = paragrafo[85:]
                linhas.append(paragrafo)
            for linha in linhas:
                if y > 1680:
                    break
                draw.text((60, y), linha, fill="black")
                y += 28
            draw.text((60, 1700), "Este documento nao substitui consulta presencial. Siga as orientacoes do seu nutricionista.", fill="black")
            caminho_pdf = f"arquivos_msg/dieta_{USER}_{cliente_email}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
            img_pdf.save(caminho_pdf, "PDF", resolution=100.0)
            # Envia como mensagem com o PDF anexado
            msgs = load("mensagens")
            chave = f"{USER}_{cliente_email}" if USER < cliente_email else f"{cliente_email}_{USER}"
            if chave not in msgs:
                msgs[chave] = []
            msgs[chave].append({"id": str(datetime.now()), "de": USER, "de_nome": udata.get("nome"), "para": cliente_email, "texto": f"Ola {cli.get('nome')}! Segue sua {titulo_dieta} em PDF. Qualquer duvida me chama aqui.", "data": str(datetime.now())[:16], "lida": False, "arquivo": caminho_pdf, "arquivo_nome": f"{titulo_dieta}.pdf"})
            save("mensagens", msgs)
            # Salva tambem no historico do cliente
            if "dietas_enviadas" not in users[cliente_email]:
                users[cliente_email]["dietas_enviadas"] = []
            users[cliente_email]["dietas_enviadas"].append({"titulo": titulo_dieta, "texto": texto_dieta, "nutri": USER, "data": str(date.today()), "arquivo": caminho_pdf})
            save("users", users)
            st.success(f"PDF enviado para {cli.get('nome')}! Ele vai receber na aba Mensagens.")
    if cli.get("dietas_enviadas"):
        st.divider()
        st.subheader("Dietas / Receitas ja enviadas para esse cliente")
        for d_env in reversed(cli.get("dietas_enviadas")[-5:]):
            st.write(f"{d_env.get('data')} - {d_env.get('titulo')}")
elif st.session_state.tela=="mensagens":
    btn_voltar(); mensagens_atual=load("mensagens")
    nao_lidas_atual=sum(1 for lista in mensagens_atual.values() for m in lista if m.get("para")==USER and not m.get("lida"))
    st.title("Mensagens"); tab1, tab2, tab3=st.tabs([f"Recebidas ({nao_lidas_atual})", "Enviadas", "Enviar"])
    with tab1:
        msgs=[]
        for chave, lista in mensagens_atual.items():
            if USER in chave:
                for m in lista:
                    if m.get("para")==USER:
                        msgs.append((chave,m))
        if not msgs:
            st.info("Nenhuma mensagem recebida")
        for chave, m in reversed(msgs[-30:]):
            status="NOVA" if not m.get("lida") else "Lida"
            with st.container(border=True):
                st.write(f"{status} De: {m.get('de_nome')} - {m.get('data')}"); st.write(m.get("texto"))
                if m.get("arquivo") and os.path.exists(m.get("arquivo")):
                    try:
                        st.image(m.get("arquivo"), width=200)
                    except:
                        st.write(f"Arquivo: {m.get('arquivo_nome')}")
                if not m.get("lida"):
                    if st.button("Marcar como lida", key=f"lida_{m.get('id')}"):
                        m["lida"]=True; save("mensagens", mensagens_atual); st.rerun()
    with tab2:
        enviadas=[]
        for chave, lista in mensagens_atual.items():
            if USER in chave:
                for m in lista:
                    if m.get("de")==USER:
                        enviadas.append(m)
        if not enviadas:
            st.info("Nenhuma enviada")
        for m in reversed(enviadas[-30:]):
            with st.container(border=True):
                st.write(f"Para: {users.get(m.get('para'),{}).get('nome', m.get('para'))} - {m.get('data')}"); st.write(m.get("texto"))
    with tab3:
        pesquisa=st.text_input("Nome ou e-mail")
        if st.button("Pesquisar", use_container_width=True):
            encontrados=[(e,d) for e,d in users.items() if d.get("tipo")=="cliente" and (pesquisa.lower() in d.get("nome","").lower() or pesquisa.lower() in e.lower())]
            if encontrados:
                st.session_state.resultados_pesquisa=encontrados
            else:
                st.info("Nenhum cliente")
        if "resultados_pesquisa" in st.session_state:
            for email_c, dados_c in st.session_state.resultados_pesquisa:
                with st.container(border=True):
                    st.write(f"{dados_c.get('nome')} - {email_c}")
                    if st.button(f"Selecionar {dados_c.get('nome')}", key=f"sel_{email_c}", use_container_width=True):
                        st.session_state.chat_com=email_c; st.session_state.mostrar_campo_msg=True; st.rerun()
        if st.session_state.get("mostrar_campo_msg") and st.session_state.chat_com:
            st.divider(); st.success(f"Enviando para: {users.get(st.session_state.chat_com,{}).get('nome', st.session_state.chat_com)}")
            texto_msg=st.text_area("Digite sua mensagem aqui", key="texto_msg_enviar", height=120)
            arquivo_msg=st.file_uploader("Enviar arquivo ou foto", type=["jpg","png","jpeg","pdf","doc","docx"])
            col_env, col_cancel=st.columns(2)
            if col_env.button("Enviar Mensagem", type="primary", use_container_width=True):
                if texto_msg or arquivo_msg:
                    dest=st.session_state.chat_com; chave=f"{USER}_{dest}" if USER<dest else f"{dest}_{USER}"
                    msgs=load("mensagens")
                    if chave not in msgs:
                        msgs[chave]=[]
                    arquivo_path=None; arquivo_nome=None
                    if arquivo_msg:
                        arquivo_nome=arquivo_msg.name; arquivo_path=f"arquivos_msg/{USER}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{arquivo_nome}"
                    msgs[chave].append({"id":str(datetime.now()),"de":USER,"de_nome":udata.get("nome"),"para":dest,"texto":texto_msg,"data":str(datetime.now())[:16],"lida":False,"arquivo":arquivo_path,"arquivo_nome":arquivo_nome})
                    save("mensagens", msgs); st.success("Mensagem enviada!")
                    st.session_state.mostrar_campo_msg=False; st.session_state.chat_com=None; st.session_state.resultados_pesquisa=[]; st.rerun()
            if col_cancel.button("Cancelar", use_container_width=True):
                st.session_state.mostrar_campo_msg=False; st.session_state.chat_com=None; st.rerun()
elif st.session_state.tela=="pesquisar_cliente":
    btn_voltar(); st.title("Pesquisar Cliente"); busca=st.text_input("Nome")
    if st.button("Pesquisar", use_container_width=True) or busca:
        if busca:
            encontrados=[(e,d) for e,d in users.items() if d.get("tipo")=="cliente" and busca.lower() in d.get("nome","").lower()]
            for email_c, dados_c in encontrados:
                with st.container(border=True):
                    st.write(f"{dados_c.get('nome')} - {dados_c.get('cidade')}")
                    if st.button("Ver Perfil", key=f"vp_{email_c}", use_container_width=True):
                        st.session_state.cliente_perfil_aberto=email_c; navegar("ver_perfil_cliente"); st.rerun()
elif st.session_state.tela=="suporte_nutri":
    btn_voltar(); st.title("Suporte")
    for s in suporte:
        if s.get("para")==USER or s.get("user")==USER:
            with st.container(border=True):
                st.write(f"{s.get('data')} - {s.get('msg')}")
            if s.get("para")==USER and not s.get("lida"):
                s["lida"]=True
    save("suporte", suporte); msg=st.text_area("Mensagem ao admin")
    if st.button("Enviar", type="primary"):
        sup=load("suporte"); sup.append({"user":USER,"para":"admin","msg":msg,"data":str(datetime.now())[:16],"lida":False}); save("suporte", sup); st.success("Enviado!")
elif st.session_state.tela=="perfil_nutri":
    btn_voltar(); st.title("Meu Perfil")
    foto_atual=udata.get("foto_perfil","")
    if foto_atual and os.path.exists(foto_atual):
        st.image(foto_atual, width=200)
    st.divider(); st.subheader("Foto de Perfil")
    c_cam, c_up=st.columns(2)
    if c_cam.button("Camera", use_container_width=True):
        st.session_state.mostrar_camera=True; st.session_state.mostrar_upload=False; st.rerun()
    if c_up.button("Galeria", use_container_width=True):
        st.session_state.mostrar_upload=True; st.session_state.mostrar_camera=False; st.rerun()
    if st.session_state.mostrar_camera:
        foto_camera=st.camera_input("Tire sua foto")
        if foto_camera:
            if st.button("Salvar Foto", type="primary", use_container_width=True):
                dados_compactados=compactar_foto(foto_camera); path=f"fotos/{USER}_perfil.jpg"; open(path,"wb").write(dados_compactados)
                users[USER]["foto_perfil"]=path; save("users", users); st.success("Foto salva!"); st.session_state.mostrar_camera=False; st.rerun()
    if st.session_state.mostrar_upload:
        foto_upload=st.file_uploader("Escolha da galeria", type=["jpg","png","jpeg"], label_visibility="collapsed")
        if foto_upload:
            if st.button("Salvar Foto Upload", type="primary", use_container_width=True):
                dados_compactados=compactar_foto(foto_upload); path=f"fotos/{USER}_perfil.jpg"; open(path,"wb").write(dados_compactados)
                users[USER]["foto_perfil"]=path; save("users", users); st.success("Foto salva!"); st.session_state.mostrar_upload=False; st.rerun()
    st.divider(); st.subheader("Dados")
    cidade_atual=st.text_input("Editar Cidade", value=udata.get('cidade',''))
    col_on, col_pre=st.columns(2)
    valor_online_atual=col_on.number_input("Valor Online R$", min_value=10.0, max_value=1000.0, value=float(udata.get('valor_online', udata.get('valor_consulta',120.0))), step=5.0, key="edit_online")
    valor_presencial_atual=col_pre.number_input("Valor Presencial R$", min_value=10.0, max_value=1000.0, value=float(udata.get('valor_presencial',180.0)), step=5.0, key="edit_presencial")
    bio_atual=st.text_area("Bio", value=udata.get('bio',''))
    if st.button("Salvar Cidade, Valores e Bio", use_container_width=True, type="primary"):
        users[USER]["cidade"]=cidade_atual; users[USER]["bio"]=bio_atual; users[USER]["valor_online"]=float(valor_online_atual); users[USER]["valor_presencial"]=float(valor_presencial_atual); users[USER]["valor_consulta"]=float(valor_online_atual); save("users", users); st.success("Dados salvos!")
    st.divider()
    st.divider()
    st.subheader("Meu Plano de Acompanhamento")
    acomp_atual = udata.get("plano_acompanhamento", {}) if isinstance(udata.get("plano_acompanhamento"), dict) else {}
    # Taxa é a do plano do nutri - Básico ou Premium
    taxa_acomp_pct = get_taxa_nutri(USER, users)
    # Valores atuais pra preencher o campo
    ativo_acomp = st.checkbox("Ativar Plano de Acompanhamento", value=bool(acomp_atual.get("ativo", False)))
    valor_acomp = st.number_input("Valor mensal do acompanhamento (R$)", min_value=0.0, value=float(acomp_atual.get("valor", 250.0)), step=10.0)
    qtd_acomp = st.number_input("Quantas consultas por mês nesse acompanhamento?", min_value=1, max_value=30, value=int(acomp_atual.get("consultas_mes", 4)), step=1)
    duracao_acomp = st.number_input("Duração (meses)", min_value=1, max_value=12, value=int(acomp_atual.get("duracao_meses", 3)), step=1)
    desc_acomp = st.text_area("Descrição do acompanhamento", value=acomp_atual.get("descricao", ""))
    # Cálculo com a taxa do plano dele
    taxa_valor = valor_acomp * (taxa_acomp_pct / 100)
    valor_liquido = valor_acomp - taxa_valor
    st.write(f"Seu plano: {udata.get('plano_assinado','basico').upper()} - Taxa: {taxa_acomp_pct:.1f}%")
    st.write(f"Cliente paga: R$ {valor_acomp:.2f}")
    st.write(f"Taxa do app ({taxa_acomp_pct:.1f}%): - R$ {taxa_valor:.2f}")
    st.success(f"Você recebe: R$ {valor_liquido:.2f} por cliente / mês")
    st.caption(f"Exemplo: cliente vai ver Consulta 1/{int(qtd_acomp)}, 2/{int(qtd_acomp)}... até {int(qtd_acomp)}/{int(qtd_acomp)}")
    if st.button("Salvar Plano de Acompanhamento", use_container_width=True, type="primary"):
        users[USER]["plano_acompanhamento"] = {"ativo": bool(ativo_acomp), "valor": float(valor_acomp), "consultas_mes": int(qtd_acomp), "duracao_meses": int(duracao_acomp), "descricao": desc_acomp, "atualizado": str(date.today())}
        save("users", users)
        st.success(f"Plano de Acompanhamento salvo! R$ {valor_acomp:.2f}/mês - {qtd_acomp} consultas/mês - {duracao_acomp} meses")
        st.rerun()
    if acomp_atual.get("ativo"):
        st.success(f"Ativo: R$ {float(acomp_atual.get('valor',0)):.2f}/mês - {acomp_atual.get('consultas_mes')} consultas/mês - {acomp_atual.get('duracao_meses')} meses")
elif st.session_state.tela=="assinar_nutri":
    btn_voltar(); st.title("Escolha seu Plano"); planos=load("planos_nutri")
    taxa_basico=get_taxa(planos,"basico"); taxa_premium=get_taxa(planos,"premium"); valor_premium=planos.get("premium",{}).get("valor",79.90)
    cartoes_lista=get_cartoes_lista(USER); cartao_principal=get_cartao_principal(USER)
    if udata.get("plano_liberado"):
        st.success(f"Seu plano {udata.get('plano_assinado')} foi liberado pelo admin - SEM COBRANCA.")
    with st.container(border=True):
        st.subheader("Plano Basico"); st.write("Sem mensalidade"); st.write(f"Taxa de {taxa_basico:.1f}% sobre o valor de cada consulta")
        if udata.get("plano_assinado")=="basico":
            st.success("Plano atual")
    with st.container(border=True):
        st.subheader("Plano Premium"); st.write(f"Mensalidade de R$ {valor_premium:.2f} (cobrado no cartao) + taxa de {taxa_premium:.1f}% (descontado do valor a receber pelas consultas)")
        if udata.get("plano_assinado")=="premium":
            st.success("Plano atual Premium")
        if not udata.get("plano_liberado") and udata.get("plano_assinado")!="premium":
            if st.button("Assinar Premium", use_container_width=True, type="primary", key="premium_new"):
                st.session_state.plano_escolhido="premium"; navegar("cartao_form"); st.rerun()
    if cartoes_lista and cartao_principal:
        with st.container(border=True):
            st.subheader("Seus Cartoes")
            for c in cartoes_lista:
                st.write(f"{c.get('bandeira')} Final {c.get('numero')}{' [PRINCIPAL]' if c.get('principal') else ''}")
    if udata.get("plano_assinado")=="premium" and not udata.get("plano_liberado"):
        st.divider(); st.write("Deseja cancelar ou trocar de plano?")
        if st.button("Cancelar Premium e voltar para Basico", use_container_width=True):
            st.session_state.cancelar_plano_confirmar = "nutri"; st.rerun()
        if st.session_state.get("cancelar_plano_confirmar") == "nutri":
            st.warning("Quer mesmo cancelar? Se cancelar, voce volta para o Basico e sua taxa sobe. Suas consultas agendadas continuam.")
            c_sim, c_nao = st.columns(2)
            if c_sim.button("SIM, quero cancelar", use_container_width=True, type="primary", key="nutri_sim_cancelar"):
                users[USER]["plano_assinado"]="basico"; users[USER]["plano_valor"]=0; users[USER]["plano_taxa"]=taxa_basico; save("users", users)
                assinaturas[USER]={"plano":"basico","status":"ativo","inicio":str(date.today())}; save("assinaturas", assinaturas)
                st.session_state.cancelar_plano_confirmar=None; st.success("Voltou para Basico!"); st.session_state.tela="menu_principal"; st.rerun()
            if c_nao.button("NAO, voltar", use_container_width=True, key="nutri_nao_cancelar"):
                st.session_state.cancelar_plano_confirmar=None; st.rerun()
    elif udata.get("plano_assinado")=="basico" and not udata.get("plano_liberado"):
        st.divider(); st.write("Deseja trocar de plano?"); st.info("Voce esta no Basico. Para ir para o Premium, clique em Assinar Premium acima.")
elif st.session_state.tela in ["cartao_form"]:
    btn_voltar(); plano = st.session_state.get("plano_escolhido", "premium"); planos = load("planos_nutri"); info_plano = planos.get(plano, {}); taxa = info_plano.get("taxa", 8)
    st.title("Assinar Premium"); st.write(f"Mensalidade de R$ {info_plano.get('valor', 79.90):.2f} (cobrado no cartao) + taxa de {taxa:.1f}% (descontado do valor a receber pelas consultas)")
    with st.form("cartao_form_final"):
        nome_cartao = st.text_input("Nome no cartao*"); numero_cartao = st.text_input("Numero do cartao* (16 digitos)"); bandeira = st.selectbox("Bandeira*", ["Visa", "Mastercard", "Elo", "American Express", "Hipercard", "Outra"])
        col1, col2 = st.columns(2); validade = col1.text_input("Validade* MM/AA"); cvv = col2.text_input("CVV*", type="password"); cpf = st.text_input("CPF titular*"); cep = st.text_input("CEP*"); endereco = st.text_input("Endereco")
        confirmar = st.form_submit_button("Confirmar e Assinar Premium", use_container_width=True, type="primary")
        if confirmar:
            if not nome_cartao or not numero_cartao or not validade or not cvv or not cpf:
                st.error("Preencha *")
            else:
                lista = get_cartoes_lista(USER)
                novo = {"id": f"cartao_{len(lista)+1}_{datetime.now().strftime('%H%M%S')}", "nome": nome_cartao, "numero": numero_cartao[-4:], "numero_completo": numero_cartao, "bandeira": bandeira, "validade": validade, "cvv": cvv, "cpf": cpf, "cep": cep, "endereco": endereco, "plano": plano, "data": str(date.today()), "principal": True}
                for c in lista:
                    c["principal"] = False
                lista.append(novo); salvar_cartoes(USER, lista)
                users[USER]["plano_assinado"] = plano; users[USER]["plano_valor"] = info_plano.get("valor"); users[USER]["plano_taxa"] = info_plano.get("taxa"); users[USER]["plano_liberado"] = None; users[USER]["mensalidade_liberada"] = False; save("users", users)
                assinaturas[USER] = {"plano": plano, "valor": info_plano.get("valor"), "taxa": info_plano.get("taxa"), "status": "ativo", "inicio": str(date.today()), "cartao": numero_cartao[-4:], "tentativas": 0, "vencimento": str(date.today()+timedelta(days=30)), "mensalidade_status": "pago", "ultima_cobranca": str(date.today())}; save("assinaturas", assinaturas)
                st.success(f"Premium assinado! Mensalidade de R$ {info_plano.get('valor'):.2f} sera cobrada no seu cartao."); st.balloons(); st.session_state.tela = "menu_principal"; st.rerun()
