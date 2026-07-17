import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog  # <-- Adicionado o simpledialog aqui
from datetime import datetime, timedelta


# 1. FUNÇÕES DE BANCO DE DADOS (LÓGICA DA CIA)
def iniciar_banco_dados():
    conexao = sqlite3.connect("escala_batalhao.db")
    cursor = conexao.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS militares (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        graduacao TEXT NOT NULL,
        antiguidade_num INTEGER NOT NULL,
        escala_vinculada TEXT NOT NULL,
        status TEXT DEFAULT 'ATIVO'
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS historico_servicos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data_servico TEXT NOT NULL,
        militar_nome TEXT NOT NULL,
        graduacao TEXT NOT NULL,
        tipo_escala TEXT NOT NULL,
        tipo_dia TEXT NOT NULL,
        tipo_alteracao TEXT DEFAULT 'REGULAR',
        justificativa TEXT
    )
    """)
    conexao.commit()
    conexao.close()

def obter_tipo_dia(data):
    feriados = ["01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-25"]
    if data.weekday() in (5, 6):
        return "Escala Vermelha"
    if data.strftime("%m-%d") in feriados:
        return "Escala Vermelha (Feriado)"
    return "Escala Preta"

def obter_militar_mais_folgado(graduacao, tipo_escala):
    conexao = sqlite3.connect("escala_batalhao.db")
    cursor = conexao.cursor()
    cursor.execute("""
        SELECT nome, antiguidade_num FROM militares 
        WHERE graduacao = ? AND escala_vinculada = ? AND status = 'ATIVO'
    """, (graduacao, tipo_escala))
    efetivo = cursor.fetchall()
    
    lista_folga = []
    hoje = datetime.now()
    
    for mil in efetivo:
            nome, num = mil
            cursor.execute("""
                SELECT data_servico FROM historico_servicos 
                WHERE militar_nome = ? AND LOWER(tipo_escala) = LOWER(?) AND tipo_alteracao != 'PERMUTA'
                ORDER BY data_servico DESC LIMIT 1
            """, (nome, tipo_escala))
            ultimo = cursor.fetchone()
            
            if ultimo:
                data_str = ultimo[0] if isinstance(ultimo, tuple) else ultimo
                data_ultimo = datetime.strptime(data_str, "%Y-%m-%d")
                # Zera as horas de ambas as datas para o cálculo de dias ser exato
                hoje_zero = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                dias_folga = (hoje_zero - data_ultimo).days
            else:
                dias_folga = 999
                
            lista_folga.append({"nome": nome, "numero": num, "dias_folga": dias_folga})

        
    conexao.close()
    return sorted(lista_folga, key=lambda x: (x["dias_folga"], x["numero"]), reverse=True)

def registrar_servico(data_alvo, militar_nome, graduacao, tipo_escala, alteracao="REGULAR", justificativa=""):
    data_str = data_alvo.strftime("%Y-%m-%d")
    dia_anterior = (data_alvo - timedelta(days=1)).strftime("%Y-%m-%d")
    dia_seguinte = (data_alvo + timedelta(days=1)).strftime("%Y-%m-%d")
    
    conexao = sqlite3.connect("escala_batalhao.db")
    cursor = conexao.cursor()
    
    # Validação das travas de interstício de 48h
    cursor.execute("""
        SELECT militar_nome FROM historico_servicos 
        WHERE data_servico IN (?, ?, ?) AND tipo_escala = ?
    """, (dia_anterior, data_str, dia_seguinte, tipo_escala))
    conflitos = [row for row in cursor.fetchall()]
    
    if militar_nome in conflitos:
        conexao.close()
        return False, f"🚫 Impedimento de 48h para {militar_nome}."
        
    tipo_dia = obter_tipo_dia(data_alvo)
    
    # Agora insere também o tipo de alteração e a justificativa no banco local
    cursor.execute("""
        INSERT INTO historico_servicos (data_servico, militar_nome, graduacao, tipo_escala, tipo_dia, tipo_alteracao, justificativa)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (data_str, militar_nome, graduacao, tipo_escala, tipo_dia, alteracao, justificativa))
    
    conexao.commit()
    conexao.close()
    return True, f"✅ {militar_nome} escalado com sucesso!"


# 2. INTERFACE GRÁFICA INTERNA (TKINTER)
class AppEscala:
    def __init__(self, root):
        self.root = root
        self.root.title("Controle de Escala - 100% Offline")
        self.root.geometry("900x600")
        
        iniciar_banco_dados()
        self.data_escala = datetime.now() + timedelta(days=1)

        # Estilo visual moderno para a tabela do Windows
        style = ttk.Style()
        style.theme_use("clam")
        
                # --- CRIAÇÃO DO SISTEMA DE ABAS DO WINDOWS ---
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self.ao_mudar_aba)

        
        # Definição dos containers de cada aba
        self.aba_admin = tk.Frame(self.notebook)
        self.aba_usuario = tk.Frame(self.notebook)
        
        self.notebook.add(self.aba_admin, text=" Painel do Administrador ")
        self.notebook.add(self.aba_usuario, text=" Visualização do Militar ")
        
        # =========================================================================
        # DESIGN DA ABA 1: ADMINISTRADOR (SEU LAYOUT ATUAL SEGURO)
        # =========================================================================
        frame_esquerdo = tk.Frame(self.aba_admin, width=280, bg="#2d3748", padx=15, pady=15)
        frame_esquerdo.pack(side=tk.LEFT, fill=tk.Y)
        
        tk.Label(frame_esquerdo, text="FILTROS DA CIA", font=("Arial", 11, "bold"), fg="#e2e8f0", bg="#2d3748").pack(anchor=tk.W, pady=5)
        
        self.combo_grad = ttk.Combobox(frame_esquerdo, values=["Soldado", "Cabo", "Sargento"], state="readonly")
        self.combo_grad.set("Sargento")
        self.combo_grad.pack(fill=tk.X, pady=5)
        self.combo_grad.bind("<<ComboboxSelected>>", self.atualizar_fila)
        
        self.combo_escala = ttk.Combobox(frame_esquerdo, values=["Guarda", "Hotelaria", "Reforço", "Plantão"], state="readonly")
        self.combo_escala.set("Guarda")
        self.combo_escala.pack(fill=tk.X, pady=5)
        self.combo_escala.bind("<<ComboboxSelected>>", self.atualizar_fila)
        
        tk.Frame(frame_esquerdo, height=2, bg="#4a5568").pack(fill=tk.X, pady=15)
        
        tk.Label(frame_esquerdo, text="CADASTRAR MILITAR", font=("Arial", 11, "bold"), fg="#e2e8f0", bg="#2d3748").pack(anchor=tk.W, pady=5)
        
        tk.Label(frame_esquerdo, text="Nome de Guerra:", fg="#cbd5e0", bg="#2d3748").pack(anchor=tk.W)
        self.ent_nome = tk.Entry(frame_esquerdo)
        self.ent_nome.pack(fill=tk.X, pady=5)
        
        tk.Label(frame_esquerdo, text="Nº Antiguidade (Maior=Recruta):", fg="#cbd5e0", bg="#2d3748").pack(anchor=tk.W)
        self.ent_num = tk.Entry(frame_esquerdo)
        self.ent_num.pack(fill=tk.X, pady=5)
        
        btn_add = tk.Button(frame_esquerdo, text="Adicionar Militar", bg="#3182ce", fg="white", font=("Arial", 10, "bold"), command=self.cadastrar_militar)
        btn_add.pack(fill=tk.X, pady=15)
        tk.Frame(frame_esquerdo, height=2, bg="#4a5568").pack(fill=tk.X, pady=15)
        tk.Label(frame_esquerdo, text="DATA DA ESCALA A GERAR", font=("Arial", 11, "bold"), fg="#e2e8f0", bg="#2d3748").pack(anchor=tk.W, pady=5)
        
        # Cria containers horizontais para os menus de data
        frame_data = tk.Frame(frame_esquerdo, bg="#2d3748")
        frame_data.pack(fill=tk.X, pady=5)
        
        # Menus de Dia, Mês e Ano
        self.combo_dia = ttk.Combobox(frame_data, values=[str(i).zfill(2) for i in range(1, 32)], state="readonly", width=4)
        self.combo_dia.set(datetime.now().strftime("%d"))
        self.combo_dia.pack(side=tk.LEFT, padx=2)
        self.combo_dia.bind("<<ComboboxSelected>>", self.atualizar_fila)
        
        self.combo_mes = ttk.Combobox(frame_data, values=[str(i).zfill(2) for i in range(1, 13)], state="readonly", width=4)
        self.combo_mes.set(datetime.now().strftime("%m"))
        self.combo_mes.pack(side=tk.LEFT, padx=2)
        self.combo_mes.bind("<<ComboboxSelected>>", self.atualizar_fila)
        
        self.combo_ano = ttk.Combobox(frame_data, values=["2026", "2027", "2028"], state="readonly", width=6)
        self.combo_ano.set(datetime.now().strftime("%Y"))
        self.combo_ano.pack(side=tk.LEFT, padx=2)
        self.combo_ano.bind("<<ComboboxSelected>>", self.atualizar_fila)

        
        frame_direito = tk.Frame(self.aba_admin, padx=15, pady=15)
        frame_direito.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self.lbl_destino = tk.Label(frame_direito, text="", font=("Arial", 12, "bold"), fg="#2b6cb0")
        self.lbl_destino.pack(anchor=tk.W, pady=5)
        
        self.tree = ttk.Treeview(frame_direito, columns=("Posição", "Nome", "Nº Antiguidade", "Folga"), show="headings")
        self.tree.heading("Posição", text="Posição")
        self.tree.heading("Nome", text="Nome de Guerra")
        self.tree.heading("Nº Antiguidade", text="Nº Antiguidade")
        self.tree.heading("Folga", text="Dias de Folga")
        self.tree.column("Posição", width=70, anchor=tk.CENTER)
        self.tree.column("Nome", width=220, anchor=tk.W)
        self.tree.column("Nº Antiguidade", width=120, anchor=tk.CENTER)
        self.tree.column("Folga", width=120, anchor=tk.CENTER)
        self.tree.pack(fill=tk.BOTH, expand=True, pady=10)
        
        btn_escala = tk.Button(frame_direito, text="ESCALAR MILITAR SELECIONADO", bg="#38a169", fg="white", font=("Arial", 11, "bold"), pady=8, command=self.escalar_militar)
        btn_escala.pack(fill=tk.X, pady=5)
        # Botão Vermelho de Exclusão inserido no painel de controle esquerdo
        btn_del = tk.Button(frame_esquerdo, text="Remover Militar da Fila", bg="#e53e3e", fg="white", font=("Arial", 10, "bold"), command=self.deletar_militar)
        btn_del.pack(fill=tk.X, pady=5)
        
        btn_permuta = tk.Button(frame_direito, text="REGISTRAR PERMUTA (TROCA PAGA)", bg="#d69e2e", fg="white", font=("Arial", 11, "bold"), pady=8, command=self.abrir_janela_permuta)
        btn_permuta.pack(fill=tk.X, pady=5)
        
        # =========================================================================
        # DESIGN DA ABA 2: VISUALIZAÇÃO DO CALENDÁRIO DO MILITAR (NOVA REQUISITADA)
        # =========================================================================
        frame_topo_user = tk.Frame(self.aba_usuario, bg="#4a5568", padx=15, pady=10)
        frame_topo_user.pack(side=tk.TOP, fill=tk.X)
        
        tk.Label(frame_topo_user, text="Filtrar Calendário:", font=("Arial", 11, "bold"), fg="white", bg="#4a5568").pack(side=tk.LEFT, padx=5)
        
        self.combo_grad_user = ttk.Combobox(frame_topo_user, values=["Soldado", "Cabo", "Sargento"], state="readonly", width=15)
        self.combo_grad_user.set("Sargento")
        self.combo_grad_user.pack(side=tk.LEFT, padx=5)
        self.combo_grad_user.bind("<<ComboboxSelected>>", self.atualizar_calendario_usuario)
        
        self.combo_escala_user = ttk.Combobox(frame_topo_user, values=["Guarda", "Hotelaria", "Reforço", "Plantão"], state="readonly", width=15)
        self.combo_escala_user.set("Guarda")
        self.combo_escala_user.pack(side=tk.LEFT, padx=5)
        self.combo_escala_user.bind("<<ComboboxSelected>>", self.atualizar_calendario_usuario)
        
        frame_corpo_user = tk.Frame(self.aba_usuario, padx=15, pady=15)
        frame_corpo_user.pack(fill=tk.BOTH, expand=True)
        
        # Tabela que lista o calendário diário e as justificativas
        self.tree_cal = ttk.Treeview(frame_corpo_user, columns=("Data", "Tipo de Dia", "Escalado / Previsão"), show="headings")
        self.tree_cal.heading("Data", text="Data do Plantão")
        self.tree_cal.heading("Tipo de Dia", text="Tipo de Escala (Cor)")
        self.tree_cal.heading("Escalado / Previsão", text="Militar de Serviço / Ocorrência")
        
        self.tree_cal.column("Data", width=120, anchor=tk.CENTER)
        self.tree_cal.column("Tipo de Dia", width=180, anchor=tk.CENTER)
        self.tree_cal.column("Escalado / Previsão", width=500, anchor=tk.W)
        self.tree_cal.pack(fill=tk.BOTH, expand=True)
        
        # Inicializa as tabelas com os dados locais
        self.atualizar_fila()
        self.atualizar_calendario_usuario()

    def atualizar_fila(self, event=None):
        grad = self.combo_grad.get()
        escala = self.combo_escala.get()
        tipo_dia = obter_tipo_dia(self.data_escala)
        
        # Se os menus já foram criados, captura a data escolhida por você
        if hasattr(self, 'combo_dia') and hasattr(self, 'combo_mes') and hasattr(self, 'combo_ano'):
            try:
                str_data = f"{self.combo_ano.get()}-{self.combo_mes.get()}-{self.combo_dia.get()}"
                self.data_escala = datetime.strptime(str_data, "%Y-%m-%d")
            except ValueError:
                messagebox.showerror("Erro de Data", "Data selecionada é inválida!")
                return
            
        tipo_dia = obter_tipo_dia(self.data_escala)
        self.lbl_destino.config(text=f"Destino da Escala: {self.data_escala.strftime('%d/%m/%Y')} - {tipo_dia}")
        
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        fila = obter_militar_mais_folgado(grad, escala)
        for idx, mil in enumerate(fila, 1):
            tag = " [PRÓXIMO]" if idx == 1 else ""
            folga_txt = "Nunca serviu" if mil['dias_folga'] == 999 else f"{mil['dias_folga']} dias"
            self.tree.insert("", tk.END, values=(f"{idx}º", f"{mil['nome']}{tag}", mil['numero'], folga_txt))
            
    def ao_mudar_aba(self, event):
        # Gatilho: recarrega tanto a fila do administrador quanto o calendário ao alternar as abas
        if self.notebook.index("current") == 0:
            self.atualizar_fila()
        elif self.notebook.index("current") == 1:
            self.atualizar_calendario_usuario()


    def cadastrar_militar(self):
        nome = self.ent_nome.get().strip()
        num = self.ent_num.get().strip()
        grad = self.combo_grad.get()
        escala = self.combo_escala.get()
        
        if not nome or not num.isdigit():
            messagebox.showerror("Erro", "Insira um Nome de Guerra válido e o Número de Antiguidade numérico!")
            return
            
        conexao = sqlite3.connect("escala_batalhao.db")
        cursor = conexao.cursor()
        cursor.execute("""
            INSERT INTO militares (nome, graduacao, antiguidade_num, escala_vinculada) 
            VALUES (?, ?, ?, ?)
        """, (nome, grad, int(num), escala))
        conexao.commit()
        conexao.close()
        
        self.ent_nome.delete(0, tk.END)
        self.ent_num.delete(0, tk.END)
        self.atualizar_fila()
        messagebox.showinfo("Sucesso", "Militar cadastrado com sucesso na Cia!")
        
    def deletar_militar(self):
        # 1. Captura a linha que o administrador selecionou na tabela
        item_selecionado = self.tree.selection()
        if not item_selecionado:
            messagebox.showwarning("Aviso", "Selecione um militar na tabela antes de clicar em Remover!")
            return
            
        valores = self.tree.item(item_selecionado, "values")
        nome_bruto = valores[1]
        
        # Isola o nome puro retirando as tags visuais da fila
        nome_militar = nome_bruto.replace(" [🏆 PRÓXIMO DA FILA]", "")
        grad = self.combo_grad.get()
        escala = self.combo_escala.get()
        
        # 2. Caixa de confirmação militar para evitar exclusões por clique acidental
        confirmar = messagebox.askyesno(
            "Confirmação de Exclusão", 
            f"Deseja realmente remover o {grad} {nome_militar} desta escala de forma permanente?"
        )
        
        if confirmar:
            conexao = sqlite3.connect("escala_batalhao.db")
            cursor = conexao.cursor()
            
            # Remove o militar da tabela de efetivo
            cursor.execute("""
                DELETE FROM militares 
                WHERE nome = ? AND graduacao = ? AND escala_vinculada = ?
            """, (nome_militar, grad, escala))
            
            conexao.commit()
            conexao.close()
            
            messagebox.showinfo("Sucesso", f"✅ {grad} {nome_militar} foi removido com sucesso do efetivo desta escala!")
            
            # 3. Força as duas abas a se atualizarem na hora com o militar excluído
            self.atualizar_fila()
            self.atualizar_calendario_usuario()


    def evaluar_nome_limpo(self, texto_bruto):
        # CORREÇÃO AQUI: Remove a tag [PRÓXIMO] do valor lido na tabela de forma segura
        return texto_bruto.replace(" [PRÓXIMO]", "")

    def escalar_militar(self):
        # 1. Captura a linha que o administrador clicou com o mouse
        item_selecionado = self.tree.selection()
        if not item_selecionado:
            messagebox.showwarning("Aviso", "Selecione um militar na tabela antes de clicar em Escalar!")
            return
            
        # 2. Extrai a lista de valores textuais da linha selecionada
        valores = self.tree.item(item_selecionado, "values")
        
        # 3. CORREÇÃO: Pega a posição [0] (ex: "1º") e o nome da posição [1]
        posicao_fila = valores[0]
        nome_militar_bruto = valores[1]
        
        # 4. Limpa a tag visual do nome para o banco de dados receber apenas o nome puro
        nome_militar = nome_militar_bruto.replace(" [🏆 PRÓXIMO DA FILA]", "")
        grad = self.combo_grad.get()
        escala = self.combo_escala.get()
        
        tipo_escalacao = "REGULAR"
        texto_justificativa = ""
        
        # 5. REGRA 5: Se a posição não for "1º", exige a justificativa do Admin
        if posicao_fila != "1º":
            texto_justificativa = simpledialog.askstring(
                "Justificativa Mandatória", 
                f"Você está pulando a fila de folga!\nDigite o motivo de escalar o {nome_militar}:"
            )
            if not texto_justificativa or texto_justificativa.strip() == "":
                messagebox.showwarning("Ação Cancelada", "A justificativa é obrigatória para militares fora do topo da fila!")
                return
            tipo_escalacao = "SUBSTITUICAO"
        
        # 6. Executa o agendamento no banco offline aplicando as travas de 48h
        sucesso, msg = registrar_servico(self.data_escala, nome_militar, grad, escala, tipo_escalacao, texto_justificativa)
        
        if sucesso:
            messagebox.showinfo("Escala Publicada", msg)
        else:
            messagebox.showerror("Bloqueio de Segurança", msg)
            
        # 7. Recarrega a tabela na tela com as folgas atualizadas
        self.atualizar_fila()
        self.atualizar_calendario_usuario()

    def abrir_janela_permuta(self):
        # 1. Cria uma nova janela popup para a Permuta
        janela_p = tk.Toplevel(self.root)
        janela_p.title("Registrar Permuta (Troca Paga)")
        janela_p.geometry("400x350")
        janela_p.grab_set() # Bloqueia a janela de trás até fechar esta
        
        grad = self.combo_grad.get()
        escala = self.combo_escala.get()
        
        # Busca no banco apenas os militares ativos dessa graduação e escala
        conexao = sqlite3.connect("escala_batalhao.db")
        cursor = conexao.cursor()
        cursor.execute("SELECT nome FROM militares WHERE graduacao = ? AND escala_vinculada = ? AND status = 'ATIVO'", (grad, escala))
        lista_nomes = [row[0] for row in cursor.fetchall()]
        conexao.close()
        
        if len(lista_nomes) < 2:
            messagebox.showwarning("Aviso", "É necessário ter pelo menos 2 militares cadastrados para realizar uma permuta!")
            janela_p.destroy()
            return

        tk.Label(janela_p, text="REGISTRAR PERMUTA INTERNA", font=("Arial", 11, "bold"), fg="#2b6cb0").pack(pady=10)
        tk.Label(janela_p, text=f"Filtro Atual: {grad} | {escala}", font=("Arial", 9, "italic")).pack()
        
    # Seleção de quem sai e quem entra
        tk.Label(janela_p, text="Militar Escalado Original (Sai):").pack(anchor=tk.W, padx=20, pady=5)
        combo_sai = ttk.Combobox(janela_p, values=lista_nomes, state="readonly")
        combo_sai.pack(fill=tk.X, padx=20)
        
        tk.Label(janela_p, text="Militar Voluntário (Entra/Paga):").pack(anchor=tk.W, padx=20, pady=5)
        combo_entra = ttk.Combobox(janela_p, values=lista_nomes, state="readonly")
        combo_entra.pack(fill=tk.X, padx=20)
        
        tk.Label(janela_p, text="Texto de Justificativa (Obrigatório):").pack(anchor=tk.W, padx=20, pady=5)
        ent_just = tk.Entry(janela_p)
        ent_just.pack(fill=tk.X, padx=20, pady=5)
        
        
        
        def confirmar_permuta_click():
            sai = combo_sai.get()
            entra = combo_entra.get()
            just = ent_just.get().strip()
            
            if not sai or not entra or not just:
                messagebox.showerror("Erro", "Todos os campos e a justificativa são obrigatórios!")
                return
            if sai == entra:
                messagebox.showerror("Erro", "O militar não pode fazer permuta com ele mesmo!")
                return
                
         # Executa a gravação com a tag "PERMUTA" (O sistema de folga vai ignorar o reset de dias)
            sucesso, msg = registrar_servico(self.data_escala, entra, grad, escala, "PERMUTA", just)
            
            if sucesso:
            # Registra também que o militar original foi substituído para controle de histórico
                conexao_local = sqlite3.connect("escala_batalhao.db")
                cursor_local = conexao_local.cursor()
                data_str = self.data_escala.strftime("%Y-%m-%d")
                tipo_dia = obter_tipo_dia(self.data_escala)
                cursor_local.execute("""
                    INSERT INTO historico_servicos (data_servico, militar_nome, graduacao, tipo_escala, tipo_dia, tipo_alteracao, justificativa)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (data_str, sai, grad, escala, tipo_dia, "PERMUTA_SAIDA", f"Permutado por {entra}. Motivo: {just}"))
                conexao_local.commit()
                conexao_local.close()
                    
                messagebox.showinfo("Sucesso", f"✅ Permuta registrada! {entra} assume o serviço de {sai}.\nA folga de ambos NÃO foi alterada.")
                janela_p.destroy()
                self.atualizar_fila()
                self.atualizar_calendario_usuario()
            else:
                messagebox.showerror("Bloqueio de Segurança", msg)

        tk.Button(janela_p, text="CONFIRMAR PERMUTA", bg="#3182ce", fg="white", font=("Arial", 10, "bold"), pady=5, command=confirmar_permuta_click).pack(fill=tk.X, padx=20, pady=15)
        
    def atualizar_calendario_usuario(self, event=None):
        # 1. Captura os filtros da aba do usuário
        grad = self.combo_grad_user.get()
        escala = self.combo_escala_user.get()
        
        # 2. Limpa as linhas antigas da tela antes de renderizar
        for item in self.tree_cal.get_children():
            self.tree_cal.delete(item)
            
        conexao = sqlite3.connect("escala_batalhao.db")
        cursor = conexao.cursor()
        
        hoje = datetime.now()
        # 3. Varre os próximos 15 dias da Cia
        for i in range(15):
            dia_foco = hoje + timedelta(days=i)
            dia_str = dia_foco.strftime("%Y-%m-%d")
            tipo_dia = obter_tipo_dia(dia_foco)
            
            # CORREÇÃO: Busca aplicando o filtro exato de texto (Maiúsculas/Minúsculas unificadas)
            cursor.execute("""
                SELECT militar_nome, tipo_alteracao, justificativa FROM historico_servicos 
                WHERE data_servico = ? 
                AND LOWER(graduacao) = LOWER(?) 
                AND LOWER(tipo_escala) = LOWER(?) 
                AND tipo_alteracao != 'PERMUTA_SAIDA'
            """, (dia_str, grad, escala))
            servico = cursor.fetchone()
            
            if servico:
                nome_militar, tipo_alt, just = servico
                # Se houver permuta ou substituição manual, expõe a justificativa do P1
                if tipo_alt != "REGULAR" and just:
                    status_txt = f"{nome_militar} (⚠️ JUSTIFICATIVA: {just})"
                else:
                    status_txt = nome_militar
            else:
                status_txt = "Sem previsão disponível"
                
            # Adiciona o dia atualizado na tabela visual
            self.tree_cal.insert("", tk.END, values=(dia_foco.strftime("%d/%m/%Y"), tipo_dia, status_txt))
            
        conexao.close()


        
if __name__ == "__main__":
    root = tk.Tk()

app = AppEscala(root)
root.mainloop()