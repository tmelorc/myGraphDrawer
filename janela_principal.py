# todo: ao sair com ctrl+q avisar se não salvo
# todo: modo simplificar: cursor borracha
# todo: modo dividir: cursor tesoura
# bug: simplificar grafo parece não funcionar
# bug: ao destacar comp. conexas e deletar tudo, os ids de cada comp. contunam destacados quando criados novos vertices; precisa limpar o destaque de alg. ao deletar tudo

import numpy as np
import sys
from typing import List, Optional
from pathlib import Path

from PyQt6.QtCore import Qt, QByteArray, QSize, QEvent, QRect, QSettings, QTimer
from PyQt6.QtGui import QAction, QColor, QFontDatabase, QIcon, QKeySequence, QBrush, QPainter, QPixmap, QActionGroup, QPen, QUndoStack, QCursor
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
    QSlider,
    QSizePolicy,
    QSplitter,
    QSplitterHandle,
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

from undo import ComandoSnapshotGrafo
from canvas_grafo import CanvasGrafo
from modelo_grafo import ModeloGrafo, parsear_texto_matriz
from gerador_grafos import GerenciadorGrafosPredefinidos, normalizar_layout
from layouts import LAYOUTS
from sobre import DialogoSobre, info_app
from docs.guia_usuario import DialogoGuiaUsuario
from mensagens import conectar_status_bar, Mensagem, notificar, notificar_sequencia, definir_mensagem_principal
from tikz import TikZ

if getattr(sys, "frozen", False):
    # Pasta onde o PyInstaller extrai/guarda os recursos embutidos (assets/)
    BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(
        sys.executable).resolve().parent))
else:
    BASE_DIR = Path(__file__).resolve().parent

PASTA_ICONES = BASE_DIR / "assets"


LIMITE_VERTICES_MATRIZ = 60

BASE_DIR = Path(__file__).resolve().parent
PASTA_ICONES = BASE_DIR / "assets"

ICON_SIZE = 28
SVG_MODO_SELECAO = "icone_modo_selecao"
SVG_MODO_VERTICE = "icone_modo_vertice"
SVG_MODO_ARESTA = "icone_modo_aresta"
SVG_MODO_POLIGONAL = "icone_modo_poligonal"
SVG_MODO_DIVIDIR = "icone_modo_dividir"
SVG_MODO_SIMPLIFICAR = "icone_modo_simplificar"
SVG_LIMPAR_DESTAQUES = "icone_limpar_destaques"
SVG_NOVO_GRAFO = "icone_novo_grafo"
SVG_ABRIR_GRAFO = "icone_abrir_grafo"
SVG_SALVAR_GRAFO = "icone_salvar_grafo"
SVG_GRADE = "icone_grade"
SVG_CENTRALIZAR = "icone_centralizar"
SVG_CURSOR_DIVIDIR = "cursor_dividir_1"
SVG_CURSOR_SIMPLIFICAR = "cursor_simplificar"
# SVG_BORRACHA = "cursor_borracha"


class _HandlePilula(QSplitterHandle):
    """Desenha um indicador centralizado de altura fixa (30px) no divisor."""

    def __init__(self, orientation: Qt.Orientation, parent: QSplitter) -> None:
        super().__init__(orientation, parent)
        self._hover = False
        self._pressionado = False

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressionado = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._pressionado = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        largura = self.width()
        altura = self.height()
        cx = largura / 2.0
        cy = altura / 2.0

        # 1. Linha divisória contínua de ponta a ponta (1px)
        if self._pressionado:
            cor_linha = QColor("#1d4ed8")
            cor_grip = QColor("#ff0000")
        elif self._hover:
            cor_linha = QColor("#2563eb")
            cor_grip = QColor("#000000")
        else:
            cor_linha = QColor("#cbd5e1")  # Cinza claro sutil (Slate 300)
            # Cinza médio para o grip (Slate 500)
            cor_grip = QColor("#64748b")

        pen_linha = QPen(cor_linha, 2.0)
        painter.setPen(pen_linha)
        # painter.drawLine(int(cx), 0, int(cx), altura)

        # # 2. Grip central (5 pontinhos verticais ocupando ~24px de altura)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(cor_grip)

        espacamento = 8.0
        raio_ponto = 1.8
        for i in range(-2, 3):  # -2, -1, 0, 1, 2 (5 pontos)
            py = cy + i * espacamento
            painter.drawEllipse(
                int(round(cx - raio_ponto)),
                int(round(py - raio_ponto)),
                int(round(raio_ponto * 2)),
                int(round(raio_ponto * 2)),
            )

        # 2. Grip central com duas linhas paralelas (24px de altura)
        # pen_grip = QPen(cor_grip, 1.2, Qt.PenStyle.SolidLine,
        #                 Qt.PenCapStyle.RoundCap)
        # painter.setPen(pen_grip)
        # meia_altura = 12
        # painter.drawLine(int(cx - 1.5), int(cy - meia_altura),
        #                  int(cx - 1.5), int(cy + meia_altura))
        # painter.drawLine(int(cx + 1.5), int(cy - meia_altura),
        #                  int(cx + 1.5), int(cy + meia_altura))

    # def paintEvent(self, event) -> None:
    #     painter = QPainter(self)
    #     painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    #     if self._pressionado:
    #         cor = QColor("#1d4ed8")
    #     elif self._hover:
    #         cor = QColor("#2563eb")
    #     else:
    #         cor = QColor("#888888")

    #     largura = self.width()
    #     altura_pilula = 30
    #     y_topo = (self.height() - altura_pilula) // 2

    #     painter.setPen(Qt.PenStyle.NoPen)
    #     painter.setBrush(cor)
    #     painter.drawRoundedRect(
    #         QRect(0, y_topo, largura, altura_pilula),
    #         largura / 2.0,
    #         largura / 2.0,
    #     )


class SplitterCompacto(QSplitter):
    def createHandle(self) -> QSplitterHandle:
        return _HandlePilula(self.orientation(), self)


class JanelaPrincipal(QMainWindow):
    """
    Janela principal do myGraphDrawer em PyQt6.
    """

    _janelas_abertas: list["JanelaPrincipal"] = []

    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        JanelaPrincipal._janelas_abertas.append(self)

        self.setWindowTitle(info_app.TITULO_JANELA)
        self.resize(1200, 900)

        conectar_status_bar(self.statusBar())
        definir_mensagem_principal(Mensagem.MODO_VERTICE)

        self.modelo = ModeloGrafo()
        self.cena = CanvasGrafo(self.modelo, self)
        self._config_tikz: dict = {}

        self.undo_stack = QUndoStack(self)
        self.undo_stack.setUndoLimit(30)

        self._arquivo_atual: str = ""
        self._ultimo_diretorio: Path = Path.cwd()

        self.css_status_bar: str = "padding: 8px 10px; font-size: 14px; border-top: 1px solid #94a3b8; background-color: #f8fafc;"

        self.css_modo_selecao: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff; background-color: {self.cena._cor_selecao.name()};"

        self.css_modo_vertice: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff; background-color: {self.cena._cor_vertice.name()};"

        self.css_modo_aresta: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff;  background-color: {self.cena._cor_aresta.name()};"

        self.css_modo_poligonal: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #ffffff;  background-color: {self.cena._cor_poligonal.name()};"

        self.css_modo_simplificar: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #000000;  background-color: {self.cena._cor_simplificar.name()};"

        self.css_modo_dividir: str = self.css_status_bar + \
            f"font-weight: bold; border-radius: 5px; color: #000000;  background-color: {self.cena._cor_dividir.name()};"

        # Cursores (checar hotspots)
        self._cursor_dividir = QCursor(
            carregar_icone_app(SVG_CURSOR_DIVIDIR).pixmap(2*ICON_SIZE, 2*ICON_SIZE), 3, 3)
        self._cursor_simplificar = QCursor(
            carregar_icone_app(SVG_CURSOR_SIMPLIFICAR).pixmap(ICON_SIZE, ICON_SIZE), 4, 20)

        self.cena.definir_cursor("simplificar", self._cursor_simplificar)
        self.cena.definir_cursor("dividir", self._cursor_dividir)

        self.splitter = SplitterCompacto(Qt.Orientation.Horizontal, self)
        self.splitter.setHandleWidth(10)
        # self.splitter.setStyleSheet("""
        #     QSplitter::handle:horizontal {
        #         background-color: #888888;
        #         border-radius: 0px;
        #         margin: 200px 0px;
        #     }
        #     QSplitter::handle:horizontal:hover {
        #         background-color: #2563eb;
        #     }
        #     QSplitter::handle:horizontal:pressed {
        #         background-color: #1d4ed8;
        #     }
        # """)
        self.splitter.addWidget(self.cena)

        self.painel_direito = self._criar_painel_analise()
        self.splitter.addWidget(self.painel_direito)

        self.splitter.setSizes([840, 400])
        self.splitter.setCollapsible(0, False)
        self.splitter.setCollapsible(1, True)
        self.setCentralWidget(self.splitter)

        self._max_recentes = 10
        # self._settings = QSettings("myGraphDrawer", "Editor de Grafos")
        self._settings = QSettings(
            QSettings.Format.IniFormat, QSettings.Scope.UserScope, "myGraphDrawer", "config")

        self._criar_icones()
        self._criar_acoes()
        self._criar_menus()
        self._criar_toolbar()
        self._criar_statusbar()

        self.cena.grafo_alterado.connect(self.atualizar_painel_analise)
        self.cena.modo_alterado.connect(self._ao_alterar_modo)
        self.cena.mensagem_status.connect(self.statusBar().showMessage)
        self.cena.vertice_hover_alterado.connect(self.destacar_linha_vertice)
        self.cena.caminho_animavel_alterado.connect(
            self.acao_animar_caminho.setEnabled)
        self.cena.animacao_estado_alterado.connect(
            self._ao_alterar_estado_animacao
        )
        self.cena.alteracao_concluida.connect(self._registrar_undo)

        # atalho_nao_planar = QShortcut(QKeySequence("Ctrl+K"), self)
        # atalho_nao_planar.activated.connect(self.canvas.destacar_subgrafo_nao_planar)

        self._definir_modo_inicial()
        self.atualizar_painel_analise()

    def _registrar_undo(
        self, estado_antes: dict, descricao: str
    ) -> None:
        """Registra uma alteração já concluída no modelo na pilha de Undo/Redo."""
        estado_depois = self.modelo.capturar_estado()
        cmd = ComandoSnapshotGrafo(
            self.modelo,
            self.cena,
            estado_antes,
            estado_depois,
            descricao,
        )
        self.undo_stack.push(cmd)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.StatusTip:
            return True  # Impede que hover em menus/toolbar apague a statusBar
        return super().event(event)

    # def changeEvent(self, event: QEvent) -> None:
    #     super().changeEvent(event)
    #     if event.type() == QEvent.Type.WindowStateChange:  # and self.isMaximized()
    #         QTimer.singleShot(0, self.cena.centralizar_grafo)

    # ========================================================================
    # 1. ÍCONES, AÇÕES, MENUS E BARRA DE FERRAMENTAS
    # ========================================================================

    def _criar_icones(self) -> None:
        """Carrega os ícones padrão do sistema mais usados na interface."""
        # QIcon("assets/planar.svg")
        estilo = self.style()
        sp = QStyle.StandardPixmap

        self.icones: dict[str, QIcon] = {
            # Arquivos e persistência
            "novo": carregar_icone_app(SVG_NOVO_GRAFO),
            "abrir": carregar_icone_app(SVG_ABRIR_GRAFO),
            "salvar": carregar_icone_app(SVG_SALVAR_GRAFO),
            # "novo": estilo.standardIcon(sp.SP_FileIcon),
            # "abrir": estilo.standardIcon(sp.SP_DialogOpenButton),
            # "salvar": estilo.standardIcon(sp.SP_DialogSaveButton),
            "salvar_como": estilo.standardIcon(sp.SP_DialogSaveButton),
            "exportar": estilo.standardIcon(sp.SP_DriveFDIcon),

            # Edição e histórico
            "desfazer": QIcon.fromTheme(
                "edit-undo", estilo.standardIcon(sp.SP_ArrowBack)
            ),
            "refazer": QIcon.fromTheme(
                "edit-redo", estilo.standardIcon(sp.SP_ArrowForward)
            ),
            "modo_selecao": carregar_icone_app(SVG_MODO_SELECAO),
            "modo_vertice": carregar_icone_app(SVG_MODO_VERTICE),
            "modo_aresta": carregar_icone_app(SVG_MODO_ARESTA),
            "modo_poligonal": carregar_icone_app(SVG_MODO_POLIGONAL),
            "modo_simplificar": carregar_icone_app(SVG_MODO_SIMPLIFICAR),
            "modo_dividir": carregar_icone_app(SVG_MODO_DIVIDIR),
            "desfazer": estilo.standardIcon(sp.SP_ArrowBack),
            "refazer": estilo.standardIcon(sp.SP_ArrowForward),
            "limpar": estilo.standardIcon(sp.SP_DialogResetButton),
            "limpar_destaques": carregar_icone_app(SVG_LIMPAR_DESTAQUES),
            "atualizar": estilo.standardIcon(sp.SP_BrowserReload),
            "aplicar": estilo.standardIcon(sp.SP_DialogApplyButton),
            "cancelar": estilo.standardIcon(sp.SP_DialogCancelButton),
            "excluir": estilo.standardIcon(sp.SP_DialogDiscardButton),
            "grade": carregar_icone_app(SVG_GRADE),
            "centralizar": carregar_icone_app(SVG_CENTRALIZAR),

            # Algoritmos, visualização e diagnóstico
            "executar": estilo.standardIcon(sp.SP_MediaPlay),
            "pausar": estilo.standardIcon(sp.SP_MediaPause),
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

        self.acao_nova_janela = QAction("Nova Janela", self)
        self.acao_nova_janela.setShortcut("Ctrl+Shift+N")
        self.acao_nova_janela.triggered.connect(self.abrir_nova_janela)

        self.acao_abrir = QAction(self.icones["abrir"], "Abrir...", self)
        self.acao_salvar = QAction(self.icones["salvar"], "Salvar", self)
        self.acao_salvar_como = QAction("Salvar Como...", self)
        self.acao_exportar_csv = QAction(
            "Exportar Matriz CSV...", self)  # self.icones["exportar"]
        self.acao_exportar_png = QAction("Exportar Grafo PNG...", self)

        self.acao_exportar_svg = QAction("Exportar Grafo SVG...", self)
        # self.acao_exportar_svg.setShortcut("Ctrl+E")  # opcional
        self.acao_exportar_svg.triggered.connect(self.exportar_svg)

        self.acao_exportar_tikz = QAction("Exportar Grafo TikZ...", self)
        self.acao_exportar_tikz.triggered.connect(self.exportar_tikz)

        self.acao_sair = QAction("Sair", self)

        # Ações do Menu Editar

        self.acao_desfazer = self.undo_stack.createUndoAction(self, "Desfazer")
        self.acao_desfazer.setIcon(self.icones["desfazer"])
        self.acao_desfazer.setShortcut(QKeySequence.StandardKey.Undo)

        self.acao_refazer = self.undo_stack.createRedoAction(self, "Refazer")
        self.acao_refazer.setIcon(self.icones["refazer"])
        self.acao_refazer.setShortcut(QKeySequence.StandardKey.Redo)

        self.acao_selecionar_tudo = QAction("Selecionar Tudo", self)
        self.acao_excluir = QAction(
            self.icones["excluir"], "Excluir Selecionado", self)
        self.acao_remover_isolados = QAction(
            "Remover Vértices Isolados", self
        )
        self.acao_remover_isolados.triggered.connect(
            self.remover_vertices_isolados
        )

        self.acao_limpar_destaques = QAction(
            self.icones["limpar_destaques"], "Limpar Cores/Destaques", self)

        # Ações de zoom
        self.acao_resetar_zoom = QAction(QIcon.fromTheme(
            "zoom-original"), "Resetar zoom (100%)", self)
        self.acao_resetar_zoom.setShortcut(QKeySequence("Ctrl+0"))
        self.acao_resetar_zoom.setToolTip("Voltar o zoom para 100% (Ctrl+0)")
        self.acao_resetar_zoom.triggered.connect(self.cena.resetar_zoom)
        self.addAction(self.acao_resetar_zoom)

        self.acao_zoom_in = QAction(QIcon.fromTheme(
            "zoom-in"), "Aumentar zoom", self)
        self.acao_zoom_in.setShortcut(QKeySequence("Ctrl++"))
        self.acao_zoom_in.setShortcut(QKeySequence("Ctrl+="))
        self.acao_zoom_in.setToolTip("Aumentar zoom (Ctrl++)")
        self.acao_zoom_in.triggered.connect(lambda: self.cena.zoom_in())
        self.addAction(self.acao_zoom_in)

        self.acao_zoom_out = QAction(QIcon.fromTheme(
            "zoom-out"), "Aumentar zoom", self)
        self.acao_zoom_out.setShortcut(QKeySequence("Ctrl+-"))
        self.acao_zoom_out.setToolTip("Aumentar zoom (Ctrl+-)")
        self.acao_zoom_out.triggered.connect(lambda: self.cena.zoom_out())
        self.addAction(self.acao_zoom_out)

        self.acao_fit = QAction(QIcon.fromTheme(
            "zoom-fit-best"), "Ajustar à tela", self)
        # ou F / Home, como preferir
        self.acao_fit.setShortcut(QKeySequence("Ctrl+Shift+0"))
        self.acao_fit.setToolTip("Ajustar o grafo ao tamanho do canvas")
        self.acao_fit.triggered.connect(lambda: self.cena.ajustar_ao_canvas())
        self.addAction(self.acao_fit)

        # Modos de edição: mutuamente exclusivos, como botões de rádio
        self.acao_modo_selecao = QAction(
            self.icones["modo_selecao"], "Modo Seleção", self)
        self.acao_modo_vertice = QAction(
            self.icones["modo_vertice"], "Modo Vértice", self)
        self.acao_modo_aresta = QAction(
            self.icones["modo_aresta"], "Modo Aresta", self)
        self.acao_modo_poligonal = QAction(
            self.icones["modo_poligonal"], "Modo Poligonal", self)
        self.acao_modo_simplificar = QAction(
            self.icones["modo_simplificar"], "Modo Simplificar", self)
        self.acao_modo_dividir = QAction(
            self.icones["modo_dividir"], "Modo Dividir", self)

        self.acao_modo_selecao.setShortcut("S")
        self.acao_modo_selecao.setCheckable(True)
        self.acao_modo_selecao.triggered.connect(
            lambda: self.cena.definir_modo("selecao"))

        self.acao_modo_vertice.setShortcut("V")
        self.acao_modo_vertice.setCheckable(True)
        self.acao_modo_vertice.setChecked(True)
        self.acao_modo_vertice.triggered.connect(
            lambda checked=False: self.cena.definir_modo("vertice"))

        self.acao_modo_aresta.setShortcut("E")
        self.acao_modo_aresta.setCheckable(True)
        self.acao_modo_aresta.triggered.connect(
            lambda checked=False: self.cena.definir_modo("aresta"))

        self.acao_modo_poligonal.setShortcut("P")
        self.acao_modo_poligonal.setCheckable(True)
        self.acao_modo_poligonal.triggered.connect(
            lambda checked=False: self.cena.definir_modo("poligonal"))

        self.acao_modo_simplificar.setShortcut("X")
        self.acao_modo_simplificar.setCheckable(True)
        self.acao_modo_simplificar.triggered.connect(
            lambda checked=False: self.cena.definir_modo("simplificar"))

        self.acao_modo_dividir.setShortcut("D")
        self.acao_modo_dividir.setCheckable(True)
        self.acao_modo_dividir.triggered.connect(
            lambda checked=False: self.cena.definir_modo("dividir"))

        self.acao_grade = QAction(self.icones["grade"], "Exibir &Grade", self)
        self.acao_grade.setCheckable(True)
        self.acao_grade.setChecked(False)
        self.acao_grade.setShortcut("Ctrl+G")
        self.acao_grade.setToolTip(
            "Exibir/ocultar a grade (Ctrl+G)")
        self.acao_grade.toggled.connect(
            self.cena.alternar_grade)
        self.addAction(self.acao_grade)

        self.grupo_modos = QActionGroup(self)
        self.grupo_modos.setExclusive(True)
        self.grupo_modos.addAction(self.acao_modo_selecao)
        self.grupo_modos.addAction(self.acao_modo_vertice)
        self.grupo_modos.addAction(self.acao_modo_aresta)
        self.grupo_modos.addAction(self.acao_modo_poligonal)
        self.grupo_modos.addAction(self.acao_modo_simplificar)
        self.grupo_modos.addAction(self.acao_modo_dividir)

        self.acao_painel_analise = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView),
            "Painel Lateral",
            self,
        )
        self.acao_painel_analise.setCheckable(True)
        self.acao_painel_analise.setChecked(True)
        self.acao_painel_analise.setShortcut("Ctrl+B")
        self.acao_painel_analise.setToolTip(
            "Exibir ou ocultar o painel lateral (Ctrl+B)")
        self.acao_painel_analise.toggled.connect(self._alternar_painel_direito)

        # Ações do Menu Algorítmo
        self.acao_componentes = QAction("Componentes Conexas", self)
        self.acao_caminho_minimo = QAction("Caminho Mínimo...", self)
        self.acao_caminho_maximo = QAction("Caminho Máximo", self)
        self.acao_sub_grafo_nao_planar = QAction("Não planaridade", self)
        self.acao_ciclo_euleriano = QAction("Euleriano (ciclo)", self)
        self.acao_caminho_euleriano = QAction("Euleriano (caminho)", self)
        self.acao_ciclo_hamiltoniano = QAction("Hamiltoniano (ciclo)", self)
        self.acao_caminho_hamiltoniano = QAction(
            "Hamiltoniano (caminho)", self)
        self.acao_pontes = QAction("Pontes", self)
        self.acao_simplificar_grafo = QAction("Simplificar Grafo", self)
        self.acao_particoes = QAction("Partições", self)

        # Ações do Menu Ajuda
        self.acao_sobre = QAction(self.icones["sobre"], "&Sobre", self)

        self.acao_guia_usuario = QAction(
            self.icones["ajuda"], "&Guia do Usuário", self)
        self.acao_guia_usuario.setShortcut("F1")
        self.acao_guia_usuario.triggered.connect(self.mostrar_guia_usuario)

        # Ação de animar caminho
        self.acao_animar_caminho = QAction(
            self.icones["executar"], "Animar Caminho", self
        )
        self.acao_animar_caminho.setToolTip(
            "Anima um ponto percorrendo o caminho destacado"
        )
        self.acao_animar_caminho.setEnabled(False)
        self.acao_animar_caminho.setShortcut("Ctrl+P")
        self.acao_animar_caminho.triggered.connect(
            lambda _checked=False:
            self.cena.alternar_play_pause_caminho()
        )

        # Ação de centralizar grafo no canvas
        self.acao_centralizar = QAction(
            # ícone padrão do tema (opcional)
            # QIcon.fromTheme("zoom-fit-best"),
            self.icones["centralizar"],
            "Centralizar grafo",
            self,
        )
        self.acao_centralizar.setShortcut(QKeySequence("Home"))
        self.acao_centralizar.setToolTip(
            "Centralizar visualização do grafo (Home)")
        self.acao_centralizar.triggered.connect(self.cena.centralizar_grafo)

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

        self.acao_excluir.setShortcut("Delete")
        self.acao_excluir.triggered.connect(self.cena.excluir_selecionados)

        self.acao_selecionar_tudo.setShortcut("Ctrl+A")
        self.acao_selecionar_tudo.triggered.connect(self.cena.selecionar_tudo)

        # Ações de Algoritmos
        self.acao_caminho_minimo.triggered.connect(
            self.executar_caminho_minimo)

        self.acao_caminho_maximo.triggered.connect(
            self.executar_caminho_maximo)

        self.acao_componentes.triggered.connect(
            self.executar_componentes_conexas)

        self.acao_simplificar_grafo.triggered.connect(self.simplificar_grafo)

        self.acao_limpar_destaques.setShortcut("Ctrl+L")
        self.acao_limpar_destaques.triggered.connect(
            self.cena.limpar_destaques_algoritmos)

        self.acao_sub_grafo_nao_planar.setShortcut("Ctrl+K")
        self.acao_sub_grafo_nao_planar.triggered.connect(
            self.cena.destacar_subgrafo_nao_planar)
        self.addAction(self.acao_sub_grafo_nao_planar)

        self.acao_ciclo_hamiltoniano.triggered.connect(
            self.cena.destacar_ciclo_hamiltoniano
        )
        self.acao_caminho_hamiltoniano.triggered.connect(
            self.cena.destacar_caminho_hamiltoniano
        )
        self.acao_ciclo_euleriano.triggered.connect(
            self.cena.destacar_ciclo_euleriano
        )
        self.acao_caminho_euleriano.triggered.connect(
            self.cena.destacar_caminho_euleriano
        )

        self.acao_particoes.triggered.connect(self.executar_particoes)

        self.acao_pontes.triggered.connect(self.executar_pontes)

        self.acao_arvore_geradora = QAction("Árvore(s) Geradora(s)", self)
        self.acao_arvore_geradora.triggered.connect(
            self.executar_arvore_geradora)

        self.acao_sobre.triggered.connect(self.mostrar_sobre)

    def _criar_menus(self) -> None:
        barra_menu = self.menuBar()

        # MENU Arquivo
        menu_arquivo = barra_menu.addMenu("&Arquivo")
        menu_arquivo.addAction(self.acao_novo)
        menu_arquivo.addAction(self.acao_nova_janela)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_abrir)
        self.menu_recentes = menu_arquivo.addMenu("Arquivos recentes")
        self._atualizar_menu_recentes()
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_salvar)
        menu_arquivo.addAction(self.acao_salvar_como)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_exportar_csv)
        menu_arquivo.addAction(self.acao_exportar_png)
        menu_arquivo.addAction(self.acao_exportar_svg)
        menu_arquivo.addAction(self.acao_exportar_tikz)
        menu_arquivo.addSeparator()
        menu_arquivo.addAction(self.acao_sair)

        # MENU Editar
        menu_editar = barra_menu.addMenu("&Editar")
        menu_editar.addAction(self.acao_desfazer)
        menu_editar.addAction(self.acao_refazer)
        menu_editar.addSeparator()

        menu_editar.addAction(self.acao_selecionar_tudo)
        menu_editar.addAction(self.acao_limpar_destaques)
        menu_editar.addAction(self.acao_excluir)
        menu_editar.addAction(self.acao_remover_isolados)
        menu_editar.addSeparator()
        menu_editar.addAction(self.acao_modo_selecao)
        menu_editar.addAction(self.acao_modo_vertice)
        menu_editar.addAction(self.acao_modo_aresta)
        menu_editar.addAction(self.acao_modo_poligonal)
        menu_editar.addAction(self.acao_modo_simplificar)
        menu_editar.addAction(self.acao_modo_dividir)
        menu_editar.addSeparator()
        menu_editar.addAction(self.acao_grade)
        menu_editar.addAction(self.acao_animar_caminho)

        # MENU Grafos
        self.gerenciador_grafos = GerenciadorGrafosPredefinidos(
            self, self.cena)
        self.gerenciador_grafos.instalar_no_menubar(barra_menu)

        # MENU Algoritmos
        menu_algoritmos = barra_menu.addMenu("Algorit&mos")
        menu_algoritmos.addAction(self.acao_arvore_geradora)
        menu_algoritmos.addAction(self.acao_caminho_maximo)
        menu_algoritmos.addAction(self.acao_caminho_minimo)
        menu_algoritmos.addAction(self.acao_componentes)
        menu_algoritmos.addAction(self.acao_caminho_euleriano)
        menu_algoritmos.addAction(self.acao_ciclo_euleriano)
        menu_algoritmos.addAction(self.acao_caminho_hamiltoniano)
        menu_algoritmos.addAction(self.acao_ciclo_hamiltoniano)
        menu_algoritmos.addAction(self.acao_particoes)
        menu_algoritmos.addAction(self.acao_pontes)

        # MENU Layout
        menu_layout = QMenu("&Layout", self)
        for nome in LAYOUTS:
            acao = QAction(nome, self)
            acao.triggered.connect(
                lambda checked=False, n=nome: self.cena.aplicar_layout(n))
            menu_layout.addAction(acao)
        menu_layout.addSeparator()
        menu_layout.addAction(self.acao_simplificar_grafo)
        menu_layout.addAction(self.acao_remover_isolados)
        barra_menu.addMenu(menu_layout)

        # MENU Ajuda
        menu_ajuda = barra_menu.addMenu("A&juda")
        menu_ajuda.addAction(self.acao_guia_usuario)
        menu_ajuda.addSeparator()
        menu_ajuda.addAction(self.acao_sobre)

    def _criar_toolbar(self) -> None:
        toolbar_arquivo = self.addToolBar("Arquivo")
        toolbar_arquivo.setMovable(False)
        toolbar_arquivo.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        toolbar_arquivo.addAction(self.acao_novo)
        toolbar_arquivo.addAction(self.acao_abrir)
        toolbar_arquivo.addAction(self.acao_salvar)
        # toolbar_arquivo.addSeparator()

        toolbar_tools = self.addToolBar("Ferramentas Principais")
        toolbar_tools.setMovable(False)
        toolbar_tools.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        toolbar_tools.addAction(self.acao_desfazer)
        toolbar_tools.addAction(self.acao_refazer)
        toolbar_tools.addSeparator()
        toolbar_tools.addAction(self.acao_modo_selecao)
        toolbar_tools.addAction(self.acao_modo_vertice)
        toolbar_tools.addAction(self.acao_modo_aresta)
        toolbar_tools.addAction(self.acao_modo_poligonal)
        toolbar_tools.addAction(self.acao_modo_simplificar)
        toolbar_tools.addAction(self.acao_modo_dividir)
        # toolbar_tools.addSeparator()

        toolbar_view = self.addToolBar("Visualizar")
        toolbar_view.setMovable(False)
        toolbar_view.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        toolbar_view.addAction(self.acao_limpar_destaques)
        toolbar_view.addAction(self.acao_grade)
        toolbar_view.addAction(self.acao_centralizar)
        toolbar_view.addAction(self.acao_animar_caminho)
        # toolbar_view.addSeparator()

        toolbar_zoom = self.addToolBar("Zoom")
        toolbar_zoom.setMovable(False)
        toolbar_zoom.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        toolbar_zoom.addAction(self.acao_fit)
        toolbar_zoom.addAction(self.acao_resetar_zoom)
        toolbar_zoom.addAction(self.acao_zoom_out)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal, self)
        self.slider_zoom.setRange(
            round(self.cena.ZOOM_MIN * 100),
            round(self.cena.ZOOM_MAX * 100),
        )
        self.slider_zoom.setValue(100)
        self.slider_zoom.setSingleStep(5)
        self.slider_zoom.setPageStep(25)
        self.slider_zoom.setFixedWidth(120)
        self.slider_zoom.setToolTip("Zoom: 100%")
        self.slider_zoom.valueChanged.connect(self._ao_mover_slider_zoom)
        self.cena.zoom_alterado.connect(self._ao_alterar_zoom_canvas)

        toolbar_zoom.addWidget(self.slider_zoom)

        self.label_zoom = QLabel("100%", self)
        self.label_zoom.setMinimumWidth(44)
        self.label_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)

        toolbar_zoom.addWidget(self.label_zoom)
        toolbar_zoom.addAction(self.acao_zoom_in)

        toolbar_painel = self.addToolBar("Painel Lateral")
        toolbar_painel.setMovable(False)
        toolbar_painel.setIconSize(QSize(ICON_SIZE, ICON_SIZE))

        espacador = QWidget(self)
        espacador.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        toolbar_painel.addWidget(espacador)
        toolbar_painel.addAction(self.acao_painel_analise)

    def _criar_statusbar(self) -> None:

        self.label_modo = QLabel(" MODO: VÉRTICE ")
        self.label_modo.setStyleSheet(self.css_modo_vertice)
        self.statusBar().addPermanentWidget(self.label_modo)
        self.statusBar().setFixedHeight(36)

        self.statusBar().setStyleSheet("""
            QStatusBar {
                padding: 8px 10px;
                font-size: 14px;
                border-top: 1px solid #94a3b8;
                background-color: #f8fafc;
            }
            QStatusBar::item {
                border: none;
            }
            """)

    def _obter_recentes(self) -> list[str]:
        lista = self._settings.value("arquivos_recentes", [], type=list)
        return [str(p) for p in lista if p]

    def _adicionar_recente(self, caminho: str) -> None:
        caminho = str(Path(caminho).resolve())
        recentes = self._obter_recentes()

        # Remove duplicata (se já existir) e coloca no topo
        if caminho in recentes:
            recentes.remove(caminho)
        recentes.insert(0, caminho)
        recentes = recentes[: self._max_recentes]

        self._settings.setValue("arquivos_recentes", recentes)
        self._atualizar_menu_recentes()

    def _limpar_recentes(self) -> None:
        self._settings.remove("arquivos_recentes")
        self._atualizar_menu_recentes()

    def _atualizar_menu_recentes(self) -> None:
        self.menu_recentes.clear()
        recentes = self._obter_recentes()

        if not recentes:
            acao_vazio = self.menu_recentes.addAction(
                "(Nenhum arquivo recente)")
            acao_vazio.setEnabled(False)
            return

        for i, caminho in enumerate(recentes, start=1):
            nome = Path(caminho).name
            acao = self.menu_recentes.addAction(f"&{i} {nome}")
            # mostra o caminho completo ao passar o mouse
            acao.setToolTip(caminho)
            acao.triggered.connect(
                lambda _, c=caminho: self._abrir_arquivo_recente(c))

        self.menu_recentes.addSeparator()
        acao_limpar = self.menu_recentes.addAction("Limpar lista")
        acao_limpar.triggered.connect(self._limpar_recentes)

    def _abrir_arquivo_recente(self, caminho: str) -> None:
        if not Path(caminho).exists():
            self.statusBar().showMessage(
                f"Arquivo não encontrado: {caminho}", 4000)
            recentes = [p for p in self._obter_recentes() if p != caminho]
            self._settings.setValue("arquivos_recentes", recentes)
            self._atualizar_menu_recentes()
            return

        self.abrir_json(caminho=caminho)
        self._adicionar_recente(caminho)

    def _ao_mover_slider_zoom(self, valor: int) -> None:
        self.label_zoom.setText(f"{valor}%")
        self.slider_zoom.setToolTip(f"Zoom: {valor}%")
        self.cena.definir_zoom(valor / 100.0)

    def _ao_alterar_zoom_canvas(self, zoom: float) -> None:
        valor = round(zoom * 100)
        self.label_zoom.setText(f"{valor}%")
        self.slider_zoom.setToolTip(f"Zoom: {valor}%")

        # blockSignals evita reexecutar _ao_mover_slider_zoom
        self.slider_zoom.blockSignals(True)
        self.slider_zoom.setValue(valor)
        self.slider_zoom.blockSignals(False)

    # =========================================================================
    # 2. PAINEL LATERAL DE ANÁLISE E MATRIZES
    # =========================================================================

    def _alternar_painel_direito(self, visivel: bool) -> None:
        if visivel:
            self.painel_direito.show()
            larguras = getattr(self, "_larguras_splitter_salvas", [840, 400])
            self.splitter.setSizes(larguras)
        else:
            self._larguras_splitter_salvas = self.splitter.sizes()
            self.painel_direito.hide()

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
        self.tabela_metricas.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection)
        self.tabela_metricas.setFocusPolicy(Qt.FocusPolicy.NoFocus)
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
            self, "Abrir matriz de adjacência", str(self._ultimo_diretorio),
            "Texto (*.txt *.csv *.tsv);;Todos os arquivos (*)")
        if not caminho:
            return
        try:
            self._ultimo_diretorio = Path(caminho).parent
            with open(caminho, "r", encoding="utf-8") as f:
                self.matriz_manual.setPlainText(f.read())
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.warning(self, "Erro ao abrir arquivo", str(exc))

    # =========================================================================
    # 3. ALGORITMOS VISUAIS
    # =========================================================================

    def executar_particoes(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            self.statusBar().showMessage("O grafo está vazio.", 3000)
            return

        particoes = self.modelo.obter_particoes_bipartido()
        if particoes is None:
            self.statusBar().showMessage("O grafo atual não é bipartido.", 4000)
            return

        particao_a, particao_b = particoes
        self.cena.destacar_particoes(particao_a, particao_b)

        a_str = ", ".join(map(str, particao_a)) if particao_a else "∅"
        b_str = ", ".join(map(str, particao_b)) if particao_b else "∅"
        self.statusBar().showMessage(
            f"Grafo bipartido — Partição A: {{{a_str}}} | Partição B: {{{b_str}}}",
            6000,
        )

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

    def executar_caminho_maximo(self) -> None:
        grafo = self.cena.modelo.grafo
        if grafo.number_of_nodes() == 0:
            self.statusBar().showMessage("O grafo está vazio.", 4000)
            return

        if grafo.number_of_edges() == 0:
            self.statusBar().showMessage(
                "Não há arestas no grafo (comprimento máximo = 0).", 4000
            )
            return

        try:
            caminho = ModeloGrafo.encontrar_caminho_mais_longo(grafo)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 5000)
            return

        if len(caminho) < 2:
            self.statusBar().showMessage("Nenhum caminho encontrado.", 4000)
            return

        self.cena.destacar_caminho_maximo(caminho)

        sequencia = " → ".join(str(v) for v in caminho)
        comprimento = len(caminho)
        self.statusBar().showMessage(
            f"Caminho máximo ({comprimento-1} arestas): {sequencia}", 8000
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
        if not pontes:
            self.statusBar().showMessage("O grafo não possui pontes.", 4000)
            return

        self.cena.destacar_pontes(pontes)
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
            f"(Uma) Árvore geradora destacada."
        )

    def simplificar_grafo(self) -> None:
        estado_antes = self.modelo.capturar_estado()
        nodes = list(self.modelo.grafo.nodes())
        simplificados = 0

        for vid in nodes:
            if self.modelo.simplificar_vertice(vid):
                simplificados += 1

        if simplificados > 0:
            self._registrar_undo(estado_antes, "Simplificar grafo")
            self.cena.grafo_alterado.emit()

            notificar_sequencia(
                Mensagem.VERTICE_SIMPLIFICADO,
                self.cena._mensagem_do_modo(),
                params_temp={
                    "num": simplificados})
        else:
            notificar(self.cena._mensagem_do_modo())
            # notificar_sequencia(
            #     ("Nenhum vértice simplificado", 3000),
            #     self.cena._mensagem_do_modo(),
            #     params_temp={}
            # )

    def remover_vertices_isolados(self) -> None:
        estado_antes = self.modelo.capturar_estado()
        removidos = self.modelo.remover_vertices_isolados()
        if not removidos:
            self.statusBar().showMessage("Nenhum vértice isolado encontrado.", 3000)
            return

        self._registrar_undo(estado_antes, "Remover vértices isolados")

        self.cena.reconstruir_do_modelo(resetar_camera=False)
        # self.cena.limpar_selecao()
        # self.cena._vertice_hover = None
        # self.cena._aresta_hover = None
        # self.cena.grafo_alterado.emit()
        # self.cena.update()

        qtd = len(removidos)
        msg = (
            f"{qtd} vértice isolado removido."
            if qtd == 1
            else f"{qtd} vértices isolados removidos."
        )
        self.statusBar().showMessage(msg, 4000)

    def _ao_alterar_estado_animacao(self, estado: str) -> None:
        if estado == "tocando":
            self.acao_animar_caminho.setIcon(self.icones["pausar"])
            self.acao_animar_caminho.setText("Pausar Animação")
            self.acao_animar_caminho.setToolTip(
                "Pausa a animação do caminho destacado"
            )
        elif estado == "pausada":
            self.acao_animar_caminho.setIcon(self.icones["executar"])
            self.acao_animar_caminho.setText("Continuar Animação")
            self.acao_animar_caminho.setToolTip(
                "Retoma a animação do caminho destacado"
            )
        else:
            self.acao_animar_caminho.setIcon(self.icones["executar"])
            self.acao_animar_caminho.setText("Animar Caminho")
            self.acao_animar_caminho.setToolTip(
                "Anima um ponto percorrendo o caminho destacado"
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

    def abrir_nova_janela(self) -> None:
        nova = JanelaPrincipal()
        # Opcional: desloca levemente para não sobrepor exatamente a atual
        nova.move(self.x() + 50, self.y() + 30)
        nova.show()

    def _ao_criar_grafo(self) -> None:
        # Criar novo grafo
        print('função executada no grafo novo')
        self.novo_grafo()

    def _ao_salvar_grafo(self) -> None:
        if not self._arquivo_atual:
            self.salvar_json()
            return

        try:
            self.modelo.salvar_json(self._arquivo_atual)
            self._ultimo_diretorio = Path(self._arquivo_atual).parent
            notificar_sequencia(
                Mensagem.SALVAR_GRAFO,
                self.cena._mensagem_do_modo(),
                params_temp={"caminho": self._arquivo_atual},
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "Erro ao Salvar", f"Não foi possível salvar o arquivo:\n{exc}"
            )

    def salvar_json(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            QMessageBox.information(
                self, "Salvar Grafo em JSON", "O grafo está vazio: não há dados para salvar."
            )
            return

        nome_sugerido = (
            Path(self._arquivo_atual).name if self._arquivo_atual else "grafo.json"
        )
        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Grafo em JSON",
            str(self._ultimo_diretorio / nome_sugerido),
            "Arquivos JSON (*.json)",
        )
        if not caminho:
            return

        if not caminho.endswith(".json"):
            caminho += ".json"

        try:
            self.modelo.salvar_json(caminho)
            self._arquivo_atual = caminho
            self._ultimo_diretorio = Path(caminho).parent
            self._atualizar_titulo()
            self._adicionar_recente(caminho)

            notificar_sequencia(
                Mensagem.SALVAR_GRAFO,
                self.cena._mensagem_do_modo(),
                params_temp={"caminho": caminho},
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "Erro ao Salvar", f"Não foi possível salvar o arquivo:\n{exc}"
            )

    def abrir_json(self, caminho: Optional[str]) -> None:
        if not caminho:
            caminho, _ = QFileDialog.getOpenFileName(
                self,
                "Abrir Grafo JSON",
                str(self._ultimo_diretorio),
                "Arquivos JSON (*.json)",
            )
            if not caminho:
                return
        else:
            caminho = caminho

        try:
            self.undo_stack.clear()
            self.modelo.carregar_json(caminho)
            self.cena.reconstruir_do_modelo()
            self._arquivo_atual = caminho
            self._ultimo_diretorio = Path(caminho).parent
            self._atualizar_titulo()
            self._adicionar_recente(caminho)

            notificar_sequencia(
                Mensagem.ABRIR_GRAFO,
                self.cena._mensagem_do_modo(),
                params_temp={"caminho": caminho},
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "Erro ao Abrir", f"Arquivo JSON inválido ou corrompido:\n{exc}"
            )

    def salvar_matriz_csv(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            QMessageBox.information(
                self, "Salvar Matriz", "O grafo está vazio: não há matriz para salvar.")
            return

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar Matriz de Adjacência",
            str(self._ultimo_diretorio / "matriz_adjacencia.csv"),
            "Arquivos CSV (*.csv);;Arquivos de texto (*.txt)",
        )
        if not caminho:
            return

        if "." not in caminho.replace("\\", "/").split("/")[-1]:
            caminho += ".csv"

        try:
            self._ultimo_diretorio = Path(caminho).parent
            self.modelo.salvar_matriz_adjacencia_csv(caminho)
            notificar_sequencia(
                Mensagem.SALVAR_MAT_ADJ,
                self.cena._mensagem_do_modo(),
                params_temp={"caminho": caminho},
            )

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
            str(self._ultimo_diretorio / "grafo.png"),
            "Imagens PNG (*.png)",
        )
        if not caminho:
            return

        if not caminho.endswith(".png"):
            caminho += ".png"

        pixmap = self.cena.grab()
        if pixmap.save(caminho, "PNG"):
            self._ultimo_diretorio = Path(caminho).parent
            notificar_sequencia(
                Mensagem.SALVAR_PNG,
                self.cena._mensagem_do_modo(),
                params_temp={"caminho": caminho},
            )

        else:
            QMessageBox.critical(
                self, "Erro", "Falha ao exportar a imagem PNG.")

    def exportar_svg(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            self.statusBar().showMessage(
                "Não há vértices para exportar.", 3000
            )
            return

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar grafo como SVG",
            "grafo.svg",
            "Arquivos SVG (*.svg)",
        )
        if not caminho:
            return

        # Garante a extensão .svg se o usuário não digitar
        if not caminho.lower().endswith(".svg"):
            caminho += ".svg"

        if self.cena.exportar_svg(caminho):
            self.statusBar().showMessage(
                f"Grafo SVG exportado para: {caminho}", 4000
            )
        else:
            QMessageBox.warning(
                self,
                "Erro ao exportar",
                f"Não foi possível salvar o arquivo SVG em:\n{caminho}",
            )

    def exportar_tikz(self) -> None:
        if self.modelo.grafo.number_of_nodes() == 0:
            self.statusBar().showMessage(
                "Não há vértices para exportar.", 3000
            )
            return

        dialogo = TikZ(self.modelo, config=self._config_tikz,  parent=self)

        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self._config_tikz = dialogo.obter_configuracoes()

    #  =========================================================================
    # 5. ATUALIZAÇÃO DE STATUS E SINCRONIA DE MODO
    # =========================================================================

    def _definir_modo_inicial(self) -> None:
        definir_mensagem_principal(Mensagem.MODO_VERTICE)
        self._ao_alterar_modo(self.cena._modo)
        self.cena.setFocus()

    def _ao_alterar_modo(self, modo: str) -> None:
        """Sincroniza botões, menu e barra de status com o modo do canvas.

        `setChecked` não emite `triggered`, então não há laço com o canvas;
        o grupo exclusivo desmarca a outra ação sozinho.
        A mensagem principal da barra de status já é definida pelo canvas.
        """

        if modo == "selecao":
            self.acao_modo_selecao.setChecked(True)
            self.label_modo.setText(" MODO: SELEÇÃO ")
            self.label_modo.setStyleSheet(self.css_modo_selecao)
        elif modo == "aresta":
            self.acao_modo_aresta.setChecked(True)
            self.label_modo.setText(" MODO: ARESTA ")
            self.label_modo.setStyleSheet(self.css_modo_aresta)
        elif modo == "poligonal":
            self.acao_modo_poligonal.setChecked(True)
            self.label_modo.setText(" MODO: POLIGONAL ")
            self.label_modo.setStyleSheet(self.css_modo_poligonal)
        elif modo == "vertice":
            self.acao_modo_vertice.setChecked(True)
            self.label_modo.setText(" MODO: VÉRTICE ")
            self.label_modo.setStyleSheet(self.css_modo_vertice)
        elif modo == "simplificar":
            self.acao_modo_simplificar.setChecked(True)
            self.label_modo.setText(" MODO: SIMPLIFICAR ")
            self.label_modo.setStyleSheet(
                self.css_modo_simplificar)
        elif modo == "dividir":
            self.acao_modo_dividir.setChecked(True)
            self.label_modo.setText(" MODO: DIVIDIR ")
            self.label_modo.setStyleSheet(self.css_modo_dividir)

        self.cena.setFocus()

        return

    def mostrar_sobre(self) -> None:
        DialogoSobre(self).exec()

    def mostrar_guia_usuario(self) -> None:
        if getattr(self, "_dialogo_guia", None) is None:
            self._dialogo_guia = DialogoGuiaUsuario(parent=None)
        self._dialogo_guia.show()
        self._dialogo_guia.raise_()
        self._dialogo_guia.activateWindow()

    def _atualizar_titulo(self) -> None:
        if self._arquivo_atual:
            self.setWindowTitle(f"{info_app.NOME} — {self._arquivo_atual}")
        else:
            self.setWindowTitle(info_app.TITULO_JANELA)

    def closeEvent(self, event) -> None:
        if getattr(self, "_dialogo_guia", None) is not None:
            self._dialogo_guia.close()

        if self in JanelaPrincipal._janelas_abertas:
            JanelaPrincipal._janelas_abertas.remove(self)
        super().closeEvent(event)

    def destacar_linha_vertice(self, vid: int | None) -> None:
        """Destaca na tabela de graus a linha correspondente ao vértice sob o cursor."""
        brush_fundo_destaque = QBrush(
            self.cena._cor_vertice_hover)
        brush_texto_destaque = QBrush(
            QColor("#000000"))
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


def carregar_icone_app(nome: str) -> QIcon:
    """Procura o ícone ao lado deste arquivo (e em assets/), com ou sem extensão, independentemente do diretório de onde o programa foi executado."""
    for pasta in (PASTA_ICONES, BASE_DIR):
        for sufixo in ("", ".svg", ".png"):
            caminho = pasta / f"{nome}{sufixo}"
            if caminho.is_file():
                return QIcon(str(caminho))
    print(
        f"AVISO: ícone '{nome}' não encontrado em {PASTA_ICONES} nem em {BASE_DIR}")
    return QIcon()


# def criar_cursor_borracha(tamanho: int = 24) -> QCursor:
#     pixmap = carregar_icone_app(SVG_BORRACHA).pixmap(tamanho, tamanho)
#     # ajustar hotspot
#     return QCursor(pixmap, 4, 20)

def criar_cursor_svg(
    svg_ou_caminho: str,
    tamanho: int = 24,
    hotspot_viewbox: tuple[float, float] = (0, 0),
    viewbox: tuple[float, float] = (24, 24),
) -> QCursor:
    pixmap = carregar_icone_app(svg_ou_caminho).pixmap(tamanho, tamanho)
    hot_x = round(hotspot_viewbox[0] * tamanho / viewbox[0])
    hot_y = round(hotspot_viewbox[1] * tamanho / viewbox[1])
    return QCursor(pixmap, hot_x, hot_y)
