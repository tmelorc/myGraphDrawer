from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from modelo_grafo import ModeloGrafo


class TikZ(QDialog):
    def __init__(self, modelo: ModeloGrafo, config: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.parent = parent
        self.modelo = modelo
        self._config_inicial = dict(config or {})
        # print(self._config_inicial)

        self.setWindowTitle("Exportar TikZ")
        self.resize(620, 420)

        layout_principal = QVBoxLayout(self)

        # Área central: menu lateral à esquerda + páginas à direita
        layout_conteudo = QHBoxLayout()

        self.menu_lateral = QListWidget()
        self.menu_lateral.setFixedWidth(160)

        self.paginas = QStackedWidget()

        # Seções iniciais (pode adicionar/remover conforme precisar)
        secoes = [
            ("Geral", self._criar_pagina_geral()),
            ("Vértices", self._criar_pagina_placeholder("Opções de vértices")),
            ("Arestas", self._criar_pagina_placeholder("Opções de arestas")),
            ("Rótulos", self._criar_pagina_placeholder("Opções de rótulos")),
        ]

        for nome, widget in secoes:
            self.menu_lateral.addItem(nome)
            self.paginas.addWidget(widget)

        self.menu_lateral.currentRowChanged.connect(
            self.paginas.setCurrentIndex)
        self.menu_lateral.setCurrentRow(0)

        layout_conteudo.addWidget(self.menu_lateral)
        layout_conteudo.addWidget(self.paginas, stretch=1)
        layout_principal.addLayout(layout_conteudo, stretch=1)

        # Botões inferiores
        botoes = QHBoxLayout()
        botoes.addStretch()

        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.clicked.connect(self.reject)

        self.btn_exportar = QPushButton("Exportar")
        self.btn_exportar.clicked.connect(self._exportar)

        botoes.addWidget(self.btn_cancelar)
        botoes.addWidget(self.btn_exportar)
        layout_principal.addLayout(botoes)

        self._carregar_configuracoes(self._config_inicial)

    def _criar_pagina_placeholder(self, texto: str) -> QWidget:
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        header = QLabel()
        header.setText(f"<b>{texto}</b>")
        # header.setStyleSheet(
        #     """
        #     color: red;

        #     """
        # )

        layout.addWidget(QLabel(texto))
        layout.addStretch()
        return pagina

    def _criar_pagina_geral(self) -> QWidget:
        pagina = QWidget()
        layout = QFormLayout(pagina)

        # Nome do arquivo TeX
        self.campo_nome_arquivo = QLineEdit("grafo.tex")
        self.campo_nome_arquivo.setPlaceholderText("o arquivo deve ser .tex")
        layout.addRow("Nome do arquivo:", self.campo_nome_arquivo)

        # Classe do documento TeX
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(["standalone", "article", "report"])
        layout.addRow("Classe do documento:", self.combo_classe)

        # Fonte do documento TeX
        self.combo_font_size = QComboBox()
        self.combo_font_size.addItems(["10pt", "11pt", "12pt"])
        layout.addRow("Fonte do documento:", self.combo_font_size)

        # Grupo de pacotes opcionais
        grupo_pacotes = QGroupBox("Pacotes extras:")
        layout_pacotes = QVBoxLayout(grupo_pacotes)

        self.checkboxes_pacotes: dict[str, QCheckBox] = {}
        for pacote in ["showframe", "geometry"]:
            chk = QCheckBox(pacote)
            self.checkboxes_pacotes[pacote] = chk
            layout_pacotes.addWidget(chk)

        layout.addRow(grupo_pacotes)

        return pagina

    def gerar_codigo(self) -> str:
        linhas: list[str] = []

        linhas.extend(self._gerar_preambulo())
        linhas.append("")
        linhas.append(r"\begin{document}")
        linhas.extend(self._gerar_ambiente_tikz())
        linhas.append(r"\end{document}")

        return "\n".join(linhas) + "\n"

    def _gerar_preambulo(self) -> list[str]:
        classe = self.combo_classe.currentText()
        fonte = self.combo_font_size.currentText()
        borda = "border=5mm" if classe == "standalone" else ""

        opcoes = ",".join(filter(None, [fonte, borda]))
        linhas = [f"\\documentclass[{opcoes}]{{{classe}}}"] if opcoes else [
            f"\\documentclass{{{classe}}}"]

        # Pacotes padrão ou opcionais
        linhas.append(r"\usepackage{tikz}")

        for pacote, chk in self.checkboxes_pacotes.items():
            if chk.isChecked():
                linhas.append(f"\\usepackage{{{pacote}}}")

        return linhas

    def _gerar_ambiente_tikz(self) -> list[str]:
        linhas = [r"\begin{tikzpicture}"]

        linhas.extend(self._gerar_vertices())
        linhas.extend(self._gerar_arestas())

        linhas.append(r"\end{tikzpicture}")
        return linhas

    def _gerar_vertices(self) -> list[str]:
        # Vai gerar as linhas \node (...) at (x, y) {id};

        linhas = []
        coords = self._converter_coordenadas_cm()
        for vid, (x, y) in coords.items():
            # x, y = self.modelo.posicoes[vid]
            code = f"    \\node ({vid}) at ({x:.2f},{y:.2f}) {{{vid}}};"
            linhas.append(code)

        return linhas

    def _gerar_arestas(self) -> list[str]:
        # Vai gerar as linhas \draw (u) -- (v);

        linhas = []
        # coords = self._converter_coordenadas_cm()
        for u, v in self.modelo.grafo.edges():
            code = f"    \\draw ({u}) -- ({v});"
            linhas.append(code)

        return linhas

    def _exportar(self) -> None:
        nome_padrao = self.campo_nome_arquivo.text().strip() or "grafo.tex"
        if not nome_padrao.lower().endswith(".tex"):
            nome_padrao += ".tex"

        # caminho = self.parent._ultimo_diretorio / "exported" / nome_padrao

        caminho, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar arquivo TikZ",
            nome_padrao,
            "Arquivos LaTeX (*.tex)",
        )
        if not caminho:
            return

        if not caminho.lower().endswith(".tex"):
            caminho += ".tex"

        try:
            print(f"salvando .tex em {caminho}")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write(self.gerar_codigo())
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Erro ao exportar",
                f"Não foi possível salvar o arquivo em:\n{caminho}\n\n{exc}",
            )
            return

        self.accept()

    def _converter_coordenadas_cm(
        self,
        largura_max_cm: float = 17.0,
        altura_max_cm: float = 25.7,
        margem_cm: float = 2.0,
    ) -> dict[int, tuple[float, float]]:
        """
        Converte as posições dos vértices (coordenadas do canvas) para centímetros,
        preservando a proporção, invertendo o eixo Y e garantindo que o grafo caiba
        dentro das dimensões úteis de uma folha A4 (21 x 29,7 cm).
        """
        posicoes = self.modelo.posicoes
        if not posicoes:
            return {}

        xs = [float(x) for x, _ in posicoes.values()]
        ys = [float(y) for _, y in posicoes.values()]

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        largura_grafo = max_x - min_x
        altura_grafo = max_y - min_y

        # Área útil real descontando eventual margem extra
        area_w = max(0.1, largura_max_cm - 2 * margem_cm)
        area_h = max(0.1, altura_max_cm - 2 * margem_cm)

        # Caso especial: apenas 1 vértice (ou todos no mesmo ponto)
        if largura_grafo == 0.0 and altura_grafo == 0.0:
            return {
                vid: (round(margem_cm, 2), round(margem_cm, 2))
                for vid in posicoes
            }

        # Fator de escala único para manter a proporção original sem distorcer o grafo
        escala_x = area_w / \
            largura_grafo if largura_grafo > 0 else float("inf")
        escala_y = area_h / altura_grafo if altura_grafo > 0 else float("inf")
        escala = min(escala_x, escala_y)

        coordenadas_cm: dict[int, tuple[float, float]] = {}
        for vid, (x, y) in posicoes.items():
            cx = (float(x) - min_x) * escala + margem_cm
            # Inverte o eixo Y: max_y do canvas vira 0 cm no TikZ
            cy = (max_y - float(y)) * escala + margem_cm
            coordenadas_cm[vid] = (round(cx, 2), round(cy, 2))

        return coordenadas_cm

    def obter_configuracoes(self) -> dict:
        """Retorna um dicionário com todas as opções escolhidas na janela."""
        return {
            "nome_arquivo": self.campo_nome_arquivo.text().strip() or "grafo.tex",
            "classe": self.combo_classe.currentText(),
            "pacotes": {
                pacote: chk.isChecked()
                for pacote, chk in self.checkboxes_pacotes.items()
            },
        }

    def _carregar_configuracoes(self, config: dict) -> None:
        """Preenche os campos da janela com valores salvos anteriormente."""
        if not config:
            return

        if "nome_arquivo" in config:
            self.campo_nome_arquivo.setText(config["nome_arquivo"])

        if "classe" in config:
            self.combo_classe.setCurrentText(config["classe"])

        pacotes = config.get("pacotes", {})
        for pacote, chk in self.checkboxes_pacotes.items():
            if pacote in pacotes:
                chk.setChecked(bool(pacotes[pacote]))
