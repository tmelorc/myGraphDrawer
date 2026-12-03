# todo: implementar a funcao modo vertice para alternar com modo aresta
# bug: no modo aresta, se 1o clique for no vazio, a notificação não fixa, pois criar vertice será chamado e isso fará a msg msg principal reaparecer

"""
SP_ArrowBack 	SP_DirIcon 	SP_MediaSkipBackward
SP_ArrowDown 	SP_DirLinkIcon 	SP_MediaSkipForward
SP_ArrowForward 	SP_DirOpenIcon 	SP_MediaStop
SP_ArrowLeft 	SP_DockWidgetCloseButton 	SP_MediaVolume
SP_ArrowRight 	SP_DriveCDIcon 	SP_MediaVolumeMuted
SP_ArrowUp 	SP_DriveDVDIcon 	SP_MessageBoxCritical
SP_BrowserReload 	SP_DriveFDIcon 	SP_MessageBoxInformation
SP_BrowserStop 	SP_DriveHDIcon 	SP_MessageBoxQuestion
SP_CommandLink 	SP_DriveNetIcon 	SP_MessageBoxWarning
SP_ComputerIcon 	SP_FileDialogBack 	SP_TitleBarCloseButton
SP_CustomBase 	SP_FileDialogContentsView 	SP_TitleBarContextHelpButton
SP_DesktopIcon 	SP_FileDialogDetailedView 	SP_TitleBarMaxButton
SP_DialogApplyButton 	SP_FileDialogEnd 	SP_TitleBarMenuButton
SP_DialogCancelButton 	SP_FileDialogInfoView 	SP_TitleBarMinButton
SP_DialogCloseButton 	SP_FileDialogListView 	SP_TitleBarNormalButton
SP_DialogDiscardButton 	SP_FileDialogNewFolder 	SP_TitleBarShadeButton
SP_DialogHelpButton 	SP_FileDialogStart 	SP_TitleBarUnshadeButton
SP_DialogNoButton 	SP_FileDialogToParent 	SP_ToolBarHorizontalExtensionButton
SP_DialogOkButton 	SP_FileIcon 	SP_ToolBarVerticalExtensionButton
SP_DialogResetButton 	SP_FileLinkIcon 	SP_TrashIcon
SP_DialogSaveButton 	SP_MediaPause 	SP_VistaShield
SP_DialogYesButton 	SP_MediaPlay 	
SP_DirClosedIcon 	SP_MediaSeekBackward 	
SP_DirHomeIcon 	SP_MediaSeekForward
"""

import numpy as np
from typing import List
from pathlib import Path

from PyQt6.QtCore import Qt, QByteArray
# from PyQt6.QtGui import QAction, QColor, QKeySequence
from PyQt6.QtGui import QAction, QColor, QFontDatabase, QIcon, QKeySequence, QBrush, QPainter, QPixmap, QActionGroup
from PyQt6.QtSvg import QSvgRenderer


from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

# from modelo_grafo import ModeloGrafo
# from gerador_grafos import GerenciadorGrafosPredefinidos

from canvas_grafo import CanvasGrafo
from modelo_grafo import ModeloGrafo, parsear_texto_matriz
from gerador_grafos import GerenciadorGrafosPredefinidos, normalizar_layout
from layouts import LAYOUTS
from sobre import DialogoSobre, info_app

from mensagens import conectar_status_bar, Mensagem, notificar, notificar_sequencia, definir_mensagem_principal


LIMITE_VERTICES_MATRIZ = 60

BASE_DIR = Path(__file__).resolve().parent
PASTA_ICONES = BASE_DIR / "assets"  # ajuste se os ícones ficam em outra pasta

# SVG_ALTERNAR_MODO = "modo_vertice_aresta.svg"
SVG_MODO_VERTICE = "icone_modo_vertice"
SVG_MODO_ARESTA = "icone_modo_aresta"
SVG_LIMPAR_DESTAQUES = "icone_limpar_destaques"


def carregar_icone_app(nome: str) -> QIcon:
    """Procura o ícone ao lado deste arquivo (e em assets/), com ou sem extensão,
    independentemente do diretório de onde o programa foi executado."""
    for pasta in (PASTA_ICONES, BASE_DIR):
        for sufixo in ("", ".svg", ".png"):
            caminho = pasta / f"{nome}{sufixo}"
            if caminho.is_file():
                return QIcon(str(caminho))
    print(
        f"AVISO: ícone '{nome}' não encontrado em {PASTA_ICONES} nem em {BASE_DIR}")
    return QIcon()

# if not caminho_svg.exists():
#     print(f"AVISO: SVG não encontrado em {caminho_svg}")

# self.icones["alternar_modo"] = QIcon(str(caminho_svg))


# def icone_de_svg(svg_texto: str, tamanho: int = 24) -> QIcon:
#     renderer = QSvgRenderer(QByteArray(svg_texto.encode("utf-8")))
#     pixmap = QPixmap(tamanho, tamanho)
#     pixmap.fill(Qt.GlobalColor.transparent)
#     painter = QPainter(pixmap)
#     renderer.render(painter)
#     painter.end()
#     return QIcon(pixmap)


class JanelaPrincipal(QMainWindow):
    """
    Janela principal do myGraphDrawer em PyQt6.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(info_app.TITULO_JANELA)
        self.resize(1200, 900)

        conectar_status_bar(self.statusBar())
        definir_mensagem_principal(Mensagem.MODO_VERTICE)
        # notificar(self.mensagem_padrao)

        self.modelo = ModeloGrafo()
        self.cena = CanvasGrafo(self.modelo, self)

        self._arquivo_atual: str = ""

        self.css_status_bar: str = "padding: 8px 8px; font-size: 14px;"

        self.css_modo_vertice: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff; background-color: {self.cena._cor_vertice.name()};"

        self.css_modo_aresta: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff;  background-color: {self.cena._cor_aresta.name()};"

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.addWidget(self.cena)

        painel_direito = self._criar_painel_analise()
        splitter.addWidget(painel_direito)

        splitter.setSizes([840, 400])
        splitter.setCollapsible(0, False)
        self.setCentralWidget(splitter)

        self._criar_icones()
        self._criar_acoes()
        self._criar_menus()
        self._criar_toolbar()
        self._criar_statusbar()

        self.cena.grafo_alterado.connect(self.atualizar_painel_analise)
        self.cena.modo_alterado.connect(self._ao_alterar_modo)
        # self.cena.mensagem_status.connect(self._exibir_mensagem_status)
        self.cena.mensagem_status.connect(self.statusBar().showMessage)
        self.cena.vertice_hover_alterado.connect(self.destacar_linha_vertice)

        # atalho_nao_planar = QShortcut(QKeySequence("Ctrl+K"), self)
        # atalho_nao_planar.activated.connect(self.canvas.destacar_subgrafo_nao_planar)

        self._definir_modo_inicial()
        self.atualizar_painel_analise()

    # def _definir_modo_inicial(self) -> None:
    #     self.cena.definir_modo("vertice")
    #     definir_mensagem_principal(Mensagem.MODO_VERTICE)

    #     # Sincroniza o estado visual da QAction na toolbar (caso seja checkable)
    #     if hasattr(self, "acao_alternar_modo"):
    #         self.acao_alternar_modo.blockSignals(True)
    #         # False = Vértice, True = Aresta
    #         self.acao_alternar_modo.setChecked(False)
    #         self.acao_alternar_modo.setIcon(self.icones["modo_vertice"])
    #         self.acao_alternar_modo.setText("Modo: Vértice")
    #         self.acao_alternar_modo.blockSignals(False)
    # =========================================================================
    # 1. ÍCONES, AÇÕES, MENUS E BARRA DE FERRAMENTAS
    # =========================================================================

    def _criar_icones(self) -> None:
        """Carrega os ícones padrão do sistema mais usados na interface."""
        # QIcon("assets/planar.svg")
        estilo = self.style()
        sp = QStyle.StandardPixmap

        self.icones: dict[str, QIcon] = {
            # Arquivos e persistência
            "novo": estilo.standardIcon(sp.SP_FileIcon),
            "abrir": estilo.standardIcon(sp.SP_DialogOpenButton),
            "salvar": estilo.standardIcon(sp.SP_DialogSaveButton),
            "salvar_como": estilo.standardIcon(sp.SP_DialogSaveButton),
            "exportar": estilo.standardIcon(sp.SP_DriveFDIcon),

            # Edição e histórico
            # "alternar_modo": QIcon(SVG_ALTERNAR_MODO),
            "modo_vertice": carregar_icone_app(SVG_MODO_VERTICE),
            "modo_aresta": carregar_icone_app(SVG_MODO_ARESTA),
            "desfazer": estilo.standardIcon(sp.SP_ArrowBack),
            "refazer": estilo.standardIcon(sp.SP_ArrowForward),
            "limpar": estilo.standardIcon(sp.SP_DialogResetButton),
            "limpar_destaques": carregar_icone_app(SVG_LIMPAR_DESTAQUES),
            "atualizar": estilo.standardIcon(sp.SP_BrowserReload),
            "aplicar": estilo.standardIcon(sp.SP_DialogApplyButton),
            "cancelar": estilo.standardIcon(sp.SP_DialogCancelButton),
            "excluir": estilo.standardIcon(sp.SP_DialogDiscardButton),

            # Algoritmos, visualização e diagnóstico
            "executar": estilo.standardIcon(sp.SP_MediaPlay),
            "parar": estilo.standardIcon(sp.SP_MediaStop),
            "info": estilo.standardIcon(sp.SP_MessageBoxInformation),
            "aviso": estilo.standardIcon(sp.SP_MessageBoxWarning),
            "erro": estilo.standardIcon(sp.SP_MessageBoxCritical),

            # Ajuda
            "sobre": estilo.standardIcon(sp.SP_MessageBoxInformation),
            "ajuda": estilo.standardIcon(sp.SP_TitleBarContextHelpButton),
        }

    def _criar_acoes(self) -> None:
        # Ações do Menu Arquivo
        self.acao_novo = QAction(self.icones["novo"], "Novo Grafo", self)
        self.acao_abrir = QAction(self.icones["abrir"], "Abrir...", self)
        self.acao_salvar = QAction(self.icones["salvar"], "Salvar", self)
        self.acao_salvar_como = QAction("Salvar Como...", self)
        self.acao_exportar_csv = QAction(
            self.icones["exportar"], "Exportar Matriz CSV...", self)
        self.acao_exportar_png = QAction("Exportar PNG...", self)
        self.acao_sair = QAction("Sair", self)

        # Ações do Menu Editar
        self.acao_selecionar_tudo = QAction("Selecionar Tudo", self)
        self.acao_excluir = QAction(
            self.icones["excluir"], "Excluir Selecionado", self)
        self.acao_limpar = QAction(
            self.icones["excluir"], "Limpar Tudo", self)
        self.acao_limpar_destaques = QAction("Limpar Cores/Destaques", self)

        # self.acao_modo_vertice = QAction(
        #     self.icones["modo_vertice"], "Modo Vértice", self)
        # self.acao_modo_aresta = QAction(
        #     self.icones["modo_aresta"], "Modo Aresta", self)

        # Modos de edição: mutuamente exclusivos, como botões de rádio
        self.acao_modo_vertice = QAction(
            self.icones["modo_vertice"], "Modo Vértice", self)
        self.acao_modo_aresta = QAction(
            self.icones["modo_aresta"], "Modo Aresta", self)
        self.acao_modo_vertice.setShortcut("V")
        self.acao_modo_vertice.setCheckable(True)
        # o canvas começa em modo vértice
        self.acao_modo_vertice.setChecked(True)
        self.acao_modo_vertice.triggered.connect(
            lambda checked=False: self.cena.definir_modo_aresta(False))

        self.acao_modo_aresta.setShortcut("E")
        self.acao_modo_aresta.setCheckable(True)
        self.acao_modo_aresta.triggered.connect(
            lambda checked=False: self.cena.definir_modo_aresta(True))

        self.grupo_modos = QActionGroup(self)
        self.grupo_modos.setExclusive(True)
        self.grupo_modos.addAction(self.acao_modo_vertice)
        self.grupo_modos.addAction(self.acao_modo_aresta)

        # Ações do Menu Algorítmo
        self.acao_componentes = QAction("Componentes Conexas", self)
        self.acao_caminho_minimo = QAction("Caminho Mínimo...", self)
        self.acao_sub_grafo_nao_planar = QAction("Não planaridade", self)
        self.acao_caminho_hamiltoniano = QAction(
            "Caminho Hamiltoniano", self)
        self.acao_pontes = QAction("Pontes", self)

        # Ações do Menu Ajuda
        self.acao_sobre = QAction(self.icones["sobre"], "&Sobre", self)

        # ATALHOS
        self.acao_novo.setShortcut(QKeySequence.StandardKey.New)
        self.acao_novo.triggered.connect(self.novo_grafo)

        self.acao_abrir.setShortcut(QKeySequence.StandardKey.Open)
        self.acao_abrir.triggered.connect(self.abrir_json)

        self.acao_salvar.setShortcut(QKeySequence.StandardKey.Save)
        self.acao_salvar.triggered.connect(self._ao_salvar_grafo)

        self.acao_salvar_como.setShortcut("Ctrl+Shift+S")
        self.acao_salvar_como.triggered.connect(self.salvar_json)

        self.acao_sair.setShortcut(QKeySequence.StandardKey.Quit)
        self.acao_sair.triggered.connect(self.close)

        self.acao_exportar_csv.triggered.connect(self.salvar_matriz_csv)
        self.acao_exportar_png.triggered.connect(self.exportar_png)

        # self.acao_modo_aresta.setShortcut("E")
        # self.acao_modo_aresta.setCheckable(True)
        # self.acao_modo_aresta.triggered.connect(self.cena.definir_modo_aresta)

        # self.acao_modo_vertice.setShortcut("V")
        # self.acao_modo_vertice.setCheckable(True)
        # self.acao_modo_vertice.triggered.connect(
        #     self.cena.alternar_modo_aresta)  # <--- arrumar aqui?

        # self.addAction(self.acao_modo_vertice)

        self.acao_excluir.setShortcut("Delete")
        self.acao_excluir.triggered.connect(self.cena.excluir_selecionados)

        # Gatilhos para demais ações
        self.acao_caminho_minimo.triggered.connect(
            self.executar_caminho_minimo)

        self.acao_componentes.triggered.connect(
            self.executar_componentes_conexas)

        # self.arvore_geradora = QAction("Árvore Geradora", self)
        # self.arvore_geradora.triggered.connect(self.executar_arvore_geradora)

        self.acao_limpar_destaques = QAction(
            self.icones["limpar_destaques"], "Limpar Cores/Destaques", self)

        self.acao_selecionar_tudo.setShortcut("Ctrl+A")
        self.acao_selecionar_tudo.triggered.connect(self.cena.selecionar_tudo)

        # teste de ação para destacar subgrafo não planar
        self.acao_sub_grafo_nao_planar.setShortcut("Ctrl+K")
        self.acao_sub_grafo_nao_planar.triggered.connect(
            self.cena.destacar_subgrafo_nao_planar)
        self.addAction(self.acao_sub_grafo_nao_planar)
        self.acao_caminho_hamiltoniano.triggered.connect(
            self.cena.destacar_caminho_hamiltoniano
        )
        self.acao_pontes.triggered.connect(self.executar_pontes)

        self.acao_arvore_geradora = QAction("Árvore(s) Geradora(s)", self)
        self.acao_arvore_geradora.triggered.connect(
            self.executar_arvore_geradora)

        self.acao_sobre.triggered.connect(self.mostrar_sobre)

    def _criar_menus(self) -> None:
        barra_menu = self.menuBar()

        menu_arquivo = barra_menu.addMenu("&Arquivo")
        menu_arquivo.addAction(self.acao_novo)
        menu_arquivo.addAction(self.acao_abrir)
        menu_arquivo.addAction(self.acao_salvar)
        menu_arquivo.addAction(self.acao_salvar_como)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_exportar_csv)
        menu_arquivo.addAction(self.acao_exportar_png)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_sair)

        menu_editar = barra_menu.addMenu("&Editar")
        menu_editar.addAction(self.acao_selecionar_tudo)
        menu_editar.addAction(self.acao_limpar_destaques)
        menu_editar.addAction(self.acao_excluir)
        menu_editar.addSeparator()
        menu_editar.addAction(self.acao_modo_aresta)
        menu_editar.addAction(self.acao_modo_vertice)

        menu_algoritmos = barra_menu.addMenu("Algorit&mos")
        menu_algoritmos.addAction(self.acao_caminho_hamiltoniano)
        menu_algoritmos.addAction(self.acao_caminho_minimo)
        menu_algoritmos.addAction(self.acao_componentes)
        menu_algoritmos.addAction(self.acao_pontes)
        menu_algoritmos.addAction(self.acao_arvore_geradora)
        menu_algoritmos.addSeparator()
        menu_algoritmos.addAction(self.acao_limpar_destaques)

        self.gerenciador_grafos = GerenciadorGrafosPredefinidos(
            self, self.cena)
        self.gerenciador_grafos.instalar_no_menubar(barra_menu)

        self.menu_layout = QMenu("&Layout", self)
        for nome in LAYOUTS:
            acao = QAction(nome, self)
            acao.triggered.connect(
                lambda checked=False, n=nome: self.cena.aplicar_layout(n))
            self.menu_layout.addAction(acao)
        barra_menu.addMenu(self.menu_layout)

        menu_ajuda = barra_menu.addMenu("A&juda")
        menu_ajuda.addAction(self.acao_sobre)

    def _criar_toolbar(self) -> None:
        # 1. Cria a barra de ferramentas
        toolbar_buttons = self.addToolBar("Arquivo")
        toolbar_buttons.setMovable(False)  # Opcional: trava a barra no topo

        # 2. Obtém ícones do tema do sistema
        # icone_novo = self.style().standardIcon(
        #     QStyle.StandardPixmap.SP_DialogNewButton)

        # icone_salvar = self.style().standardIcon(
        #     QStyle.StandardPixmap.SP_DialogSaveButton)

        # # 3. Cria a ação, vincula atalho e conecta ao método de salvar
        # self.acao_salvar = QAction(icone_salvar, "Salvar", self)
        # self.acao_salvar.setShortcut(QKeySequence.StandardKey.Save)  # Ctrl+S
        # self.acao_salvar.setStatusTip("Salvar grafo atual")
        # self.acao_salvar.triggered.connect(self._ao_salvar_grafo)

        # 4. Adiciona a ação como botão na toolbar
        toolbar_buttons.addAction(self.acao_novo)
        toolbar_buttons.addAction(self.acao_abrir)
        toolbar_buttons.addAction(self.acao_salvar)
        toolbar_buttons.addSeparator()

        toolbar = QToolBar("Ferramentas Principais", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        # toolbar.addAction(self.acao_novo)
        # toolbar.addAction(self.acao_abrir)
        # toolbar.addAction(self.acao_salvar)
        # toolbar.addSeparator()
        toolbar.addAction(self.acao_modo_vertice)
        toolbar.addAction(self.acao_modo_aresta)
        # toolbar.addAction(self.acao_excluir)
        toolbar.addAction(self.acao_limpar_destaques)
        toolbar.addSeparator()
        # toolbar.addAction(self.acao_caminho_minimo)
        # toolbar.addAction(self.acao_componentes)
        toolbar.addAction(self.acao_pontes)

        # toolbar.addSeparator()
        # btn_layout = QToolButton(toolbar)
        # btn_layout.setText("Layout")
        # btn_layout.setToolTip(
        #     "Reorganizar os vértices com um layout automático")
        # btn_layout.setMenu(self.menu_layout)
        # btn_layout.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        # toolbar.addWidget(btn_layout)

    def _criar_statusbar(self) -> None:
        self.label_modo = QLabel(" MODO: VÉRTICE ")
        self.label_modo.setStyleSheet(self.css_modo_vertice)
        self.statusBar().addPermanentWidget(self.label_modo)

        # self.label_author = QLabel(f"by {info_app.AUTOR}")
        # self.statusBar().addPermanentWidget(self.label_author)
        # barra_status = self.statusBar()
        # barra_status
        self.statusBar().setStyleSheet(self.css_status_bar
                                       # """
                                       #     QStatusBar {
                                       #         font-size: 14px;
                                       #         padding: 8px 8px;
                                       #         color: #000000;
                                       #     }
                                       # """
                                       )

    # =========================================================================
    # 2. PAINEL LATERAL DE ANÁLISE E MATRIZES
    # =========================================================================

    def _criar_painel_analise(self) -> QWidget:
        container = QWidget(self)
        container.setMinimumWidth(260)
        layout_principal = QVBoxLayout(container)
        layout_principal.setContentsMargins(4, 4, 4, 4)

        abas = QTabWidget(container)

        # --- ABA 1: PROPRIEDADES E GRAUS ---
        widget_props = QWidget()
        layout_props = QVBoxLayout(widget_props)

        layout_props.addWidget(QLabel("<b>Propriedades Gerais</b>"))

        self.tabela_metricas = QTableWidget(0, 2)
        self.tabela_metricas.setHorizontalHeaderLabels(
            ["Propriedade", "Valor"])
        self.tabela_metricas.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive)
        self.tabela_metricas.horizontalHeader().setStretchLastSection(True)
        self.tabela_metricas.setColumnWidth(0, 190)
        self.tabela_metricas.verticalHeader().setVisible(False)
        self.tabela_metricas.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        layout_props.addWidget(self.tabela_metricas)

        layout_props.addWidget(QLabel("<b>Vértices</b>"))

        self.tabela_graus = QTableWidget(0, 4)
        self.tabela_graus.setHorizontalHeaderLabels(
            ["Vértice", "Grau", "Corte", "Vizinhos"])
        self.tabela_graus.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive)
        self.tabela_graus.horizontalHeader().setStretchLastSection(True)
        self.tabela_graus.setColumnWidth(0, 65)
        self.tabela_graus.setColumnWidth(1, 55)
        self.tabela_graus.verticalHeader().setVisible(False)
        self.tabela_graus.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_graus.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection)
        self.tabela_graus.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        layout_props.addWidget(self.tabela_graus)

        abas.addTab(widget_props, "Propriedades")

        # --- ABA 2: MATRIZES ---
        widget_matrizes = QWidget()
        layout_matrizes = QVBoxLayout(widget_matrizes)

        linha_topo_load_matrizes = QHBoxLayout()
        self.btn_load_matrizes = QPushButton("De um arquivo")
        self.btn_load_matrizes.clicked.connect(self.carregar_matriz_de_arquivo)
        linha_topo_load_matrizes.addWidget(self.btn_load_matrizes)
        layout_matrizes.addLayout(linha_topo_load_matrizes)

        self.matriz_manual = QTextEdit()
        self.matriz_manual.setFixedHeight(120)
        self.matriz_manual.setAcceptRichText(False)  # evita colar formatação
        self.matriz_manual.setFont(
            QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.matriz_manual.setPlaceholderText(
            "Digite a matriz de adjacência, separando valores por espaços e "
            "linhas por quebras de linha. Por exemplo:\n0 1 0\n1 0 1\n0 1 0")
        layout_matrizes.addWidget(self.matriz_manual)

        self.btn_criar_da_matriz = QPushButton(
            "Criar grafo a partir da matriz")
        self.btn_criar_da_matriz.clicked.connect(self.criar_grafo_da_matriz)
        layout_matrizes.addWidget(self.btn_criar_da_matriz)
        layout_matrizes.addSpacing(8)

        linha_topo_mat = QHBoxLayout()
        self.combo_matriz = QComboBox()
        self.combo_matriz.addItems([
            "Matriz de Adjacência (A)",
            "Matriz de Incidência (B)",
            "Matriz Laplaciana (L = D - A)",
        ])
        self.combo_matriz.currentIndexChanged.connect(
            self._atualizar_tabela_matriz)
        linha_topo_mat.addWidget(self.combo_matriz)

        btn_copiar_mat = QPushButton("Copiar")
        btn_copiar_mat.clicked.connect(self._copiar_matriz_clipboard)
        linha_topo_mat.addWidget(btn_copiar_mat)

        layout_matrizes.addLayout(linha_topo_mat)

        self.tabela_matriz = QTableWidget(0, 0)
        self.tabela_matriz.horizontalHeader().setDefaultSectionSize(38)
        self.tabela_matriz.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection)
        self.tabela_matriz.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabela_matriz.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        layout_matrizes.addWidget(self.tabela_matriz)

        abas.addTab(widget_matrizes, "Matrizes")

        layout_principal.addWidget(abas)
        return container

    def atualizar_painel_analise(self) -> None:
        metricas = self.modelo.calcular_todas_metricas()
        self.tabela_metricas.setRowCount(len(metricas))
        for linha, (nome, valor) in enumerate(metricas):
            self.tabela_metricas.setItem(linha, 0, QTableWidgetItem(nome))
            item_val = QTableWidgetItem(valor)
            item_val.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_metricas.setItem(linha, 1, item_val)

        nos = self.modelo.vertices_ordenados()
        vertices_corte = self.modelo.obter_vertices_de_corte()
        self.tabela_graus.setRowCount(len(nos))

        for linha, vid in enumerate(nos):
            grau = self.modelo.grafo.degree(vid)
            vizinhos = sorted(self.modelo.grafo.neighbors(vid))
            vizinhos_str = ", ".join(map(str, vizinhos)) if vizinhos else "-"
            eh_corte = vid in vertices_corte

            item_id = QTableWidgetItem(str(vid))
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_grau = QTableWidgetItem(str(grau))
            item_grau.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            item_corte = QTableWidgetItem("Sim" if eh_corte else "Não")
            item_corte.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.tabela_graus.setItem(linha, 0, item_id)
            self.tabela_graus.setItem(linha, 1, item_grau)
            self.tabela_graus.setItem(linha, 2, item_corte)
            self.tabela_graus.setItem(linha, 3, QTableWidgetItem(vizinhos_str))

        self._atualizar_tabela_matriz()

    def _atualizar_tabela_matriz(self) -> None:
        idx = self.combo_matriz.currentIndex()

        if idx == 0:
            nos, mat = self.modelo.obter_matriz_adjacencia()
            cab_linhas = [str(v) for v in nos]
            cab_colunas = [str(v) for v in nos]
        elif idx == 1:
            nos, arestas, mat = self.modelo.obter_matriz_incidencia()
            cab_linhas = [str(v) for v in nos]
            cab_colunas = [f"{{{u},{v}}}" for u, v in arestas]
        else:
            nos, mat = self.modelo.obter_matriz_laplaciana()
            cab_linhas = [str(v) for v in nos]
            cab_colunas = [str(v) for v in nos]

        linhas, colunas = mat.shape
        self.tabela_matriz.setRowCount(linhas)
        self.tabela_matriz.setColumnCount(colunas)
        self.tabela_matriz.setVerticalHeaderLabels(cab_linhas)
        self.tabela_matriz.setHorizontalHeaderLabels(cab_colunas)

        for r in range(linhas):
            for c in range(colunas):
                val = int(mat[r, c])
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if val != 0:
                    item.setBackground(QColor("#e8f2ff"))
                self.tabela_matriz.setItem(r, c, item)

        nos = sorted(self.modelo.grafo.nodes())
        n = len(nos)
        self._nos_matriz = nos  # Guarda o mapeamento índice da linha/coluna -> ID real do vértice

        # # self.tabela_adjacencia.blockSignals(True)
        # try:
        #     self.tabela_adjacencia.setRowCount(n)
        #     self.tabela_adjacencia.setColumnCount(n)

        #     labels = [str(v) for v in nos]
        #     self.tabela_adjacencia.setHorizontalHeaderLabels(labels)
        #     self.tabela_adjacencia.setVerticalHeaderLabels(labels)

        #     for i, u in enumerate(nos):
        #         for j, v in enumerate(nos):
        #             valor = "1" if self.modelo.grafo.has_edge(u, v) else "0"
        #             item = QTableWidgetItem(valor)
        #             item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        #             if i == j:
        #                 # Diagonal principal não é editável em grafo simples
        #                 item.setFlags(item.flags() & ~
        #                               Qt.ItemFlag.ItemIsEditable)
        #             else:
        #                 item.setFlags(
        #                     item.flags() | Qt.ItemFlag.ItemIsEditable)

        #             self.tabela_adjacencia.setItem(i, j, item)
        # finally:
        #     self.tabela_adjacencia.blockSignals(False)

    def _copiar_matriz_clipboard(self) -> None:
        linhas = self.tabela_matriz.rowCount()
        colunas = self.tabela_matriz.columnCount()
        if linhas == 0 or colunas == 0:
            return

        texto_linhas: List[str] = []
        for r in range(linhas):
            vals = [self.tabela_matriz.item(r, c).text()
                    for c in range(colunas)]
            texto_linhas.append(" ".join(vals))

        QApplication.clipboard().setText("\n".join(texto_linhas))
        self.statusBar().showMessage("Matriz copiada para a área de transferência!", 3000)

    def criar_grafo_da_matriz(self) -> None:
        try:
            matriz = parsear_texto_matriz(self.matriz_manual.toPlainText())
        except ValueError as exc:
            QMessageBox.warning(self, "Matriz inválida", str(exc))
            return

        n = matriz.shape[0]
        if n > LIMITE_VERTICES_MATRIZ:
            QMessageBox.warning(
                self, "Matriz grande demais",
                f"O limite é {LIMITE_VERTICES_MATRIZ} vértices (a matriz tem {n}).")
            return

        if self.modelo.grafo.number_of_nodes() > 0:
            resp = QMessageBox.question(
                self, "Criar grafo",
                "Substituir o grafo atual pelo grafo da matriz? "
                "Alterações não salvas serão perdidas.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if resp != QMessageBox.StandardButton.Yes:
                return

        grafo, pos_nx = self.modelo.carregar_de_matriz_adjacencia(matriz)
        pos_pixels = normalizar_layout(
            pos_nx,
            largura=float(max(400, self.cena.width())),
            altura=float(max(300, self.cena.height())))
        self.modelo.substituir_grafo(grafo, pos_pixels)
        self.cena.reconstruir_do_modelo()

        # O grafo agora não corresponde a nenhum arquivo salvo
        self._arquivo_atual = ""
        # self.setWindowTitle("myGraphDrawer — Editor e Analisador de Grafos")
        self._atualizar_titulo()

        # Avisa o que foi ajustado silenciosamente pelo modelo
        avisos = []
        if np.any(np.diag(matriz) != 0):
            avisos.append("diagonal ignorada")
        if not np.array_equal(matriz, matriz.T):
            avisos.append(
                "matriz assimétrica (aresta criada se houver valor em qualquer sentido)")
        if np.any(matriz > 1):
            avisos.append("valores maiores que 1 tratados como 1")
        msg = (f"Grafo criado a partir da matriz ({grafo.number_of_nodes()} vértices, "
               f"{grafo.number_of_edges()} arestas).")
        if avisos:
            msg += " Obs.: " + "; ".join(avisos) + "."
        self.statusBar().showMessage(msg, 10000)

    def carregar_matriz_de_arquivo(self) -> None:
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Abrir matriz de adjacência", "",
            "Texto (*.txt *.csv *.tsv);;Todos os arquivos (*)")
        if not caminho:
            return
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                self.matriz_manual.setPlainText(f.read())
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "Erro ao abrir arquivo", str(exc))

    # =========================================================================
    # 3. ALGORITMOS VISUAIS
    # =========================================================================

    def executar_caminho_minimo(self) -> None:
        nos = self.modelo.vertices_ordenados()
        if len(nos) < 2:
            QMessageBox.information(
                self, "Caminho Mínimo", "Crie pelo menos 2 vértices no grafo.")
            return

        opcoes = [str(v) for v in nos]
        selecionados = self.cena.obter_vertices_selecionados()
        idx_origem = opcoes.index(str(selecionados[0])) if len(
            selecionados) >= 1 else 0
        idx_destino = min(1, len(opcoes) - 1) if idx_origem == 0 else 0

        # Cria o diálogo único com Origem e Destino
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Caminho Mínimo")
        dialogo.setMinimumWidth(260)

        layout = QFormLayout(dialogo)

        combo_origem = QComboBox(dialogo)
        combo_origem.addItems(opcoes)
        combo_origem.setCurrentIndex(idx_origem)

        combo_destino = QComboBox(dialogo)
        combo_destino.addItems(opcoes)
        combo_destino.setCurrentIndex(idx_destino)

        layout.addRow("Vértice de Origem:", combo_origem)
        layout.addRow("Vértice de Destino:", combo_destino)

        botoes = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialogo,
        )
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        layout.addRow(botoes)

        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return

        u = int(combo_origem.currentText())
        v = int(combo_destino.currentText())
        caminho = self.modelo.calcular_caminho_minimo(u, v)

        if caminho is None:
            self.cena.limpar_destaques_algoritmos()
            QMessageBox.warning(
                self, "Caminho Mínimo", f"Não existe caminho entre os vértices {u} e {v}.")
        else:
            self.cena.destacar_caminho_minimo(caminho)
            seq_str = " → ".join(map(str, caminho))
            self.statusBar().showMessage(
                f"Caminho mínimo ({u} até {v}): {seq_str} (comprimento: {len(caminho) - 1})"
            )

    def executar_componentes_conexas(self) -> None:
        componentes = self.modelo.obter_componentes_conexas()
        if not componentes:
            return
        self.cena.destacar_componentes_conexas(componentes)
        self.statusBar().showMessage(
            f"Exibindo {len(componentes)} componente(s) conexa(s).")

    def executar_pontes(self) -> None:
        pontes = self.modelo.obter_pontes()
        self.cena.destacar_pontes(pontes)
        if not pontes:
            self.statusBar().showMessage("O grafo não possui pontes.", 4000)
            return
        lista = ", ".join(f"{u}–{v}" for u, v in pontes[:8])
        if len(pontes) > 8:
            lista += ", ..."
        self.statusBar().showMessage(
            f"{len(pontes)} ponte(s) encontrada(s): {lista}", 6000)

    def executar_arvore_geradora(self) -> None:
        arvore = self.modelo.obter_arvore_geradora()
        if arvore is None:
            QMessageBox.information(
                self, "Árvore Geradora", "Não foi possível detectar uma árvore geradora.")
            return
        self.cena.destacar_arvore_geradora(arvore)
        self.statusBar().showMessage(
            f"Árvore(s) geradora(s) destacada(s)."
        )

    # =========================================================================
    # 4. PERSISTÊNCIA (NOVO, SALVAR JSON, ABRIR JSON, SALVAR MAT ADJ, EXPORTAR PNG)
    # =========================================================================

    def novo_grafo(self) -> None:
        if self.modelo.grafo.number_of_nodes() > 0:
            resp = QMessageBox.question(
                self,
                "Novo Grafo",
                "Deseja limpar o grafo atual? Alterações não salvas serão perdidas.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if resp != QMessageBox.StandardButton.Yes:
                return

        self.cena.limpar_tudo()
        self._arquivo_atual = ""
        self._atualizar_titulo()

        notificar(Mensagem.NOVO_GRAFO)
        # if self.cena.modo_aresta:
        #     notificar_sequencia(Mensagem.NOVO_GRAFO, Mensagem.MODO_ARESTA)
        # else:
        #     notificar_sequencia(Mensagem.NOVO_GRAFO, Mensagem.MODO_VERTICE)
        # self.statusBar().showMessage("Novo grafo criado.", 3000)

    def _ao_salvar_grafo(self) -> None:
        # Sua lógica de salvamento aqui
        # print('função executada no botão salvar')
        if self._arquivo_atual == "":
            # print('executar salvar como')
            self.salvar_json()
        else:
            # print('apenas salvar com mesmo nome')
            self.modelo.salvar_json(self._arquivo_atual)

    def _ao_criar_grafo(self) -> None:
        # Criar novo grafo
        print('função executada no grafo novo')
        self.novo_grafo(self)

    def salvar_json(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            QMessageBox.information(
                self, "Salvar Grafo em JSON", "O grafo está vazio: não há dados para salvar.")
            return

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Grafo em JSON",
            self._arquivo_atual or "grafo.json",
            "Arquivos JSON (*.json)",
        )
        if not caminho:
            return

        if not caminho.endswith(".json"):
            caminho += ".json"

        try:
            self.modelo.salvar_json(caminho)
            self._arquivo_atual = caminho
            self._atualizar_titulo()

            # todo: arrumar a exibição das msg na status bar ao salvar
            # if self.cena.modo_aresta:
            #     notificar_sequencia(Mensagem.SALVAR_GRAFO, Mensagem.MODO_ARESTA, params_temp={
            #                         "caminho": caminho})
            # else:
            #     notificar_sequencia(Mensagem.SALVAR_GRAFO, Mensagem.MODO_VERTICE, params_temp={
            #                         "caminho": caminho})

        except Exception as exc:
            QMessageBox.critical(self, "Erro ao Salvar",
                                 f"Não foi possível salvar o arquivo:\n{exc}")

    def abrir_json(self) -> None:
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir Grafo JSON",
            "",
            "Arquivos JSON (*.json)",
        )
        if not caminho:
            return

        try:
            self.modelo.carregar_json(caminho)
            self.cena.reconstruir_do_modelo()
            self._arquivo_atual = caminho
            self._atualizar_titulo()

            if self.cena.modo_aresta:
                notificar_sequencia(Mensagem.ABRIR_GRAFO, Mensagem.MODO_ARESTA, params_temp={
                                    "caminho": caminho})
            else:
                notificar_sequencia(Mensagem.ABRIR_GRAFO, Mensagem.MODO_VERTICE, params_temp={
                                    "caminho": caminho})

            # notificar(Mensagem.ABRIR_GRAFO, caminho=caminho)
            # self.statusBar().showMessage(
            #     f"Grafo carregado de: {caminho}", 4000)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao Abrir",
                                 f"Arquivo JSON inválido ou corrompido:\n{exc}")

    def salvar_matriz_csv(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            QMessageBox.information(
                self, "Salvar Matriz", "O grafo está vazio: não há matriz para salvar.")
            return

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Matriz de Adjacência",
            "matriz_adjacencia.csv",
            "Arquivos CSV (*.csv);;Arquivos de texto (*.txt)",
        )
        if not caminho:
            return

        if "." not in caminho.replace("\\", "/").split("/")[-1]:
            caminho += ".csv"

        try:
            self.modelo.salvar_matriz_adjacencia_csv(caminho)
            if self.cena.modo_aresta:
                notificar_sequencia(Mensagem.SALVAR_MAT_ADJ, Mensagem.MODO_ARESTA, params_temp={
                                    "caminho": caminho})
            else:
                notificar_sequencia(Mensagem.SALVAR_MAT_ADJ, Mensagem.MODO_VERTICE, params_temp={
                                    "caminho": caminho})

            # self.statusBar().showMessage(
            #     f"Matriz de adjacência salva em: {caminho}", 4000)
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao Salvar",
                                 f"Não foi possível salvar o arquivo:\n{exc}")

    def exportar_png(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            QMessageBox.information(
                self, "Exportar PNG", "O grafo está vazio: não há imagem para exportar.")
            return

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Imagem PNG",
            "grafo.png",
            "Imagens PNG (*.png)",
        )
        if not caminho:
            return

        if not caminho.endswith(".png"):
            caminho += ".png"

        pixmap = self.cena.grab()
        if pixmap.save(caminho, "PNG"):
            if self.cena.modo_aresta:
                notificar_sequencia(Mensagem.SALVAR_PNG, Mensagem.MODO_ARESTA, params_temp={
                    "caminho": caminho})
            else:
                notificar_sequencia(Mensagem.SALVAR_PNG, Mensagem.MODO_VERTICE, params_temp={
                    "caminho": caminho})
        else:
            QMessageBox.critical(
                self, "Erro", "Falha ao exportar a imagem PNG.")

    # =========================================================================
    # 5. ATUALIZAÇÃO DE STATUS E SINCRONIA DE MODO
    # =========================================================================

    # def _ao_alterar_modo(self, modo_aresta_ativo: bool) -> None:
    #     if modo_aresta_ativo:
    #         self.cena.definir_modo("aresta")
    #         definir_mensagem_principal(Mensagem.MODO_ARESTA)
    #         self.acao_alternar_modo.setIcon(self.icones["modo_aresta"])
    #         self.acao_alternar_modo.setText("Modo: Aresta")
    #     else:
    #         self.cena.definir_modo("vertice")
    #         definir_mensagem_principal(Mensagem.MODO_VERTICE)
    #         self.acao_alternar_modo.setIcon(self.icones["modo_vertice"])
    #         self.acao_alternar_modo.setText("Modo: Vértice")

    def _definir_modo_inicial(self) -> None:
        definir_mensagem_principal(Mensagem.MODO_VERTICE)
        self._ao_alterar_modo(self.cena.modo_aresta)

    def _ao_alterar_modo(self, modo_aresta_ativo: bool) -> None:
        """Sincroniza botões, menu e barra de status com o modo do canvas.

        `setChecked` não emite `triggered`, então não há laço com o canvas;
        o grupo exclusivo desmarca a outra ação sozinho.
        A mensagem principal da barra de status já é definida pelo canvas.
        """
        if modo_aresta_ativo:
            self.acao_modo_aresta.setChecked(True)
            self.label_modo.setText(" MODO: ARESTA ")
            self.label_modo.setStyleSheet(self.css_modo_aresta)
        else:
            self.acao_modo_vertice.setChecked(True)
            self.label_modo.setText(" MODO: VÉRTICE ")
            self.label_modo.setStyleSheet(self.css_modo_vertice)

    # verificar se ainda é usada

    def _exibir_mensagem_status(self, texto: str) -> None:
        self.statusBar().showMessage(texto)

    def mostrar_sobre(self) -> None:
        DialogoSobre(self).exec()

    def _atualizar_titulo(self) -> None:
        if self._arquivo_atual:
            self.setWindowTitle(f"{info_app.NOME} — {self._arquivo_atual}")
        else:
            self.setWindowTitle(info_app.TITULO_JANELA)

    def destacar_linha_vertice(self, vid: int | None) -> None:
        """Destaca na tabela de graus a linha correspondente ao vértice sob o cursor."""
        brush_fundo_destaque = QBrush(
            self.cena._cor_vertice_hover)
        brush_texto_destaque = QBrush(
            QColor("#0000000"))
        brush_padrao = QBrush()

        for linha in range(self.tabela_graus.rowCount()):
            item_id = self.tabela_graus.item(linha, 0)
            if item_id is None:
                continue

            # Recomenda-se guardar o int puro no UserRole ao popular a tabela:
            # item.setData(Qt.ItemDataRole.UserRole, vid)
            id_linha = item_id.data(Qt.ItemDataRole.UserRole)
            if id_linha is None:
                id_linha = int(item_id.text())

            eh_alvo = (vid is not None and id_linha == vid)
            brush_fundo = brush_fundo_destaque if eh_alvo else brush_padrao
            brush_texto = brush_texto_destaque if eh_alvo else brush_padrao

            for coluna in range(self.tabela_graus.columnCount()):
                celula = self.tabela_graus.item(linha, coluna)
                if celula is not None:
                    celula.setBackground(brush_fundo)
                    celula.setForeground(brush_texto)
                    fonte = celula.font()
                    fonte.setBold(eh_alvo)
                    celula.setFont(fonte)
            # Rola a tabela suavemente caso o vértice esteja fora da área visível
            if eh_alvo:
                self.tabela_graus.scrollToItem(
                    item_id,
                    QAbstractItemView.ScrollHint.PositionAtCenter
                )
