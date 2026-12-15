from pathlib import Path
from typing import List, Tuple

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    # QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)


PASTA_DOCS = Path(__file__).resolve().parent

SECOES_GUIA: List[Tuple[str, str]] = [
    ("1. Visão Geral", "01_visao_geral.html"),
    ("2. Modos de Edição", "02_modos_edicao.html"),
    ("3. Atalhos", "03_atalhos.html"),
    ("4. Algoritmos", "04_algoritmos.html"),
    ("5. Painel de Análise", "05_painel_analise.html"),
    ("6. Grafos, Layouts e Arquivos", "06_grafos_layouts_arquivos.html"),
]


class DialogoGuiaUsuario(QWidget):
    """Janela não modal com o Guia do Usuário do myGraphDrawer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Guia do Usuário — myGraphDrawer")
        self.resize(920, 620)
        self.setMinimumSize(680, 440)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)

        atalho_fechar = QShortcut(QKeySequence("Escape"), self)
        atalho_fechar.activated.connect(self.close)

        self._montar_interface()
        if self.lista_secoes.count() > 0:
            self.lista_secoes.setCurrentRow(0)

    def _montar_interface(self) -> None:
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(10, 10, 10, 10)
        layout_principal.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        # Painel esquerdo: índice de tópicos
        self.lista_secoes = QListWidget(splitter)
        self.lista_secoes.setMinimumWidth(200)
        self.lista_secoes.setMaximumWidth(280)
        self.lista_secoes.setFont(QFont("Sans Serif", 10))
        self.lista_secoes.setStyleSheet("""
            QListWidget {
                background-color: #f8fafc;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 4px;
                outline: none;
            }
            QListWidget::item {
                padding: 9px 10px;
                border-radius: 4px;
                color: #1e293b;
            }
            QListWidget::item:hover {
                background-color: #e2e8f0;
            }
            QListWidget::item:selected {
                background-color: #2563eb;
                color: #ffffff;
                font-weight: bold;
            }
        """)

        for titulo, arquivo in SECOES_GUIA:
            item = QListWidgetItem(titulo)
            item.setData(Qt.ItemDataRole.UserRole, arquivo)
            self.lista_secoes.addItem(item)

        # Painel direito: visualizador HTML
        self.visor_html = QTextBrowser(splitter)
        self.visor_html.setOpenExternalLinks(True)
        self.visor_html.setReadOnly(True)
        self.visor_html.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
        )
        self.visor_html.viewport().setCursor(Qt.CursorShape.IBeamCursor)
        self.visor_html.setStyleSheet("""
            QTextBrowser {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
        """)

        splitter.addWidget(self.lista_secoes)
        splitter.addWidget(self.visor_html)
        splitter.setSizes([230, 670])
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)

        layout_principal.addWidget(splitter, stretch=1)

        # Rodapé
        rodape = QHBoxLayout()
        dica = QLabel(
            "Dica: Você pode manter este guia aberto enquanto edita o grafo.")
        dica.setStyleSheet("color: #64748b; font-size: 12px;")
        rodape.addWidget(dica)
        rodape.addStretch()

        btn_fechar = QPushButton("Fechar")
        btn_fechar.setMinimumWidth(90)
        btn_fechar.clicked.connect(self.close)
        rodape.addWidget(btn_fechar)

        layout_principal.addLayout(rodape)

        self.lista_secoes.currentRowChanged.connect(self._ao_selecionar_secao)

    def _ao_selecionar_secao(self, indice: int) -> None:
        if indice < 0 or indice >= len(SECOES_GUIA):
            return

        _, nome_arquivo = SECOES_GUIA[indice]
        caminho = PASTA_DOCS / nome_arquivo

        if not caminho.is_file():
            self.visor_html.setHtml(
                f"<h2>Arquivo não encontrado</h2><p>Não foi possível localizar <code>{caminho}</code>.</p>"
            )
            return

        self.visor_html.setSource(QUrl.fromLocalFile(str(caminho)))
        self.visor_html.viewport().setCursor(Qt.CursorShape.IBeamCursor)
        self.visor_html.verticalScrollBar().setValue(0)
