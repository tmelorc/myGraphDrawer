# todo: se aresta está selecionada, ao destacar como adjacente em um vértice, colorir a aresta selecionada como as demais adjacentes, voltando à cor de seleção após tirar o mouse do vértice.
# todo: melhorar o undo/redo, pois no modo poligonal, volta de um em um. decidir o que fazer
# todo: decidir se usa tempo constante para o grafo todo ou para cada aresta


import math
import networkx as nx
from contextlib import contextmanager
from typing import Dict, List, Optional, Set, Tuple
from PyQt6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QSize, pyqtSignal, QEasingCurve, QVariantAnimation, QAbstractAnimation
from PyQt6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPen, QIcon, QCursor
from PyQt6.QtWidgets import QWidget, QRubberBand
from PyQt6.QtSvg import QSvgGenerator

from sobre import info_app
from modelo_grafo import ModeloGrafo
from layouts import normalizar_layout, LAYOUTS
from mensagens import Mensagem, notificar, notificar_sequencia, definir_mensagem_principal


class CanvasGrafo(QWidget):
    """
    Canvas 2D desenhado diretamente via QPainter (paintEvent) usando PyQt6.
    Inclui destaque de vizinhança e arestas incidentes ao passar o mouse (hover).
    Permite seleção múltipla de objetos no modo SELEÇÃO.
    """

    grafo_alterado = pyqtSignal()
    modo_alterado = pyqtSignal(str)
    mensagem_status = pyqtSignal(str, int)
    vertice_hover_alterado = pyqtSignal(object)  # int (ID do vértice) ou None
    caminho_animavel_alterado = pyqtSignal(bool)
    animacao_estado_alterado = pyqtSignal(
        str)  # "parada", "tocando", "pausada"
    alteracao_concluida = pyqtSignal(dict, str)  # (estado_antes, descricao)
    zoom_alterado = pyqtSignal(float)

    RAIO_VERTICE = 20
    TOLERANCIA_ARESTA = 8.0
    TAMANHO_GRADE = 40  # Lado de cada quadrado da grade (em pixels)
    ZOOM_MIN = 0.25
    ZOOM_MAX = 4.0
    FATOR_ZOOM = 1.15
    NIVEIS_ZOOM = (0.25, 0.50, 0.75, 1.0, 1.25, 1.50, 2.0, 2.5, 3.0, 4.0)

    def __init__(self, modelo: ModeloGrafo, parent=None) -> None:
        super().__init__(parent)
        self.modelo: ModeloGrafo = modelo

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

        # Estado de interação
        self._modo = "vertice"
        self.modo_selecao: bool = False
        self.modo_aresta: bool = False
        self.modo_poligonal: bool = False
        self.modo_simplificar: bool = False
        self.modo_dividir: bool = False

        self._selecionando_area: bool = False
        self._inicio_selecao: QPoint | None = None
        self._rubber_band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        # Não funciona: teria que desenhar o rect na raça
        # self._rubber_band.setStyleSheet("""
        #     QRubberBand {
        #         border: 3px solid #2563eb;
        #         background-color: rgba(37, 99, 235, 35);
        #     }
        # """)

        # Para deslocar o canvas (pan)
        self._offset = QPointF(0.0, 0.0)
        self._pan_inicio_pos = QPointF(0.0, 0.0)
        self._pan_ultima_pos = QPointF(0.0, 0.0)
        self._pan_pos_grafo: Tuple[float, float] = (0.0, 0.0)
        self._fazendo_pan: bool = False
        self._pan_moveu: bool = False

        # Cursores
        self._cursores: dict[str, QCursor] = {}

        # Zoom
        self._zoom: float = 1.0

        # Undo
        self._estado_antes_arraste: Optional[dict] = None

        self._vertice_hover: Optional[int] = None
        self._aresta_hover: Optional[Tuple[int, int]] = None
        self._origem_aresta_recem_criada: bool = False
        self._origem_poligonal_recem_criada: bool = False

        # Estado de seleção múltipla
        self._vertices_selecionados: Set[int] = set()
        self._arestas_selecionadas: Set[Tuple[int, int]] = set()
        self._origem_aresta: Optional[int] = None
        self._modo_anterior_selecao_tudo: Optional[str] = None

        self._ultima_pos_mouse: QPointF | None = None

        # Estado do modo poligonal
        self._ultimo_vertice_poligonal: Optional[int] = None
        self._pos_mouse_poligonal: Optional[Tuple[float, float]] = None

        # Estado de seleção em algoritmo
        self._arestas_selecionadas_alg: Set[Tuple[int, int]] = set()

        # Controle de arraste e clique
        self._arrastando_selecao: bool = False
        self._arrastando_vertice: Optional[int] = None
        self._arrastando_aresta: Optional[Tuple[int, int]] = None
        self._vertice_ja_estava_selecionado: bool = False
        self._aresta_ja_estava_selecionada: bool = False
        self._houve_arraste: bool = False
        self._clique_inicial_x: float = 0.0
        self._clique_inicial_y: float = 0.0
        self._ultimo_x: float = 0.0
        self._ultimo_y: float = 0.0

        # Cores especiais para algoritmos
        self._cores_vertices_alg: Dict[int, QColor] = {}
        self._cores_arestas_alg: Dict[Tuple[int, int], QColor] = {}

        # Recursos gráficos pré-alocados: cores, linhas, fontes
        self._cor_fundo = QColor("#ffffff")
        # Grade de fundo
        self._mostrar_grade: bool = False
        self._pen_grade = QPen(QColor("#e2e8f0"), 1.0, Qt.PenStyle.SolidLine)
        self._pen_grade_destaque = QPen(
            QColor("#cbd5e1"), 1.2, Qt.PenStyle.SolidLine)

        # Seleção Label - Roxo
        self._cor_selecao = QColor("#7c3aed")

        # Vértices - Azul
        self._cor_vertice = QColor("#2563eb")
        self._cor_vertice_hover = QColor("#60a5fa")
        self._cor_vertice_vizinho = QColor("#93c5fd")
        self._cor_vertice_selecionado = QColor("#1d4ed8")

        # Arestas - Laranja
        self._cor_aresta = QColor("#ea580c")
        self._cor_aresta_hover = QColor("#fb923c")
        self._cor_aresta_vizinho = QColor("#9333ea")
        self._cor_aresta_selecionado = QColor("#9a3412")

        # Poligonal - Laranja Escuro ou algo assim
        self._cor_poligonal = QColor("#2FB21B")
        # self._cor_aresta_hover = QColor("#fb923c")
        # self._cor_aresta_vizinho = QColor("#9333ea")
        # self._cor_aresta_selecionado = QColor("#9a3412")

        # Simplificar
        self._cor_simplificar = QColor("#E284CD")

        # Dividir
        self._cor_dividir = QColor("#ECEC1A")

        self._pen_preview_poligonal = QPen(
            self._cor_poligonal, 2.2, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap
        )

        # Outros
        self._cor_off = QColor("#e2e8f0")
        self._cor_vertice_off = QColor("#CBD5E1")
        self._cor_aresta_off = QColor("#E2E8F0")
        self._cor_origem_aresta = QColor("#be123c")

        # precisa deletar essa e reescrever
        self._cor_selecionado = QColor("#ff3300")

        self._cor_kuratowski = QColor("#16A34A")  # verde folha
        # self._cor_kuratowski = QColor("#059669") # verde esmeralda

        # Destaque do subgrafo
        self._cor_vertice_alg = QColor("#86efac")
        self._cor_aresta_alg = QColor("#16a34a")

        # Cor extremos de caminho
        self._cor_extremos = QColor("#fbbf24")  # Âmbar

        # Texto dos vértices
        self._cor_texto_vertice_subgrafo = QColor("#14532d")
        # self._cor_texto_vertice_off = QColor("#94a3b8")
        self._cor_texto_vertice_off = QColor("#ffffff")

        self._cores_textos_alg: dict[int, QColor] = {}

        # Estado da animação de percurso em caminhos
        self._caminho_animavel: List[int] = []
        # self._pos_ponto_animado: Optional[Tuple[float, float]] = None
        self._progresso_animacao: Optional[float] = None
        self._animacao_caminho: Optional[QVariantAnimation] = None
        # self._cor_ponto_animado = QColor("#fde047")
        self._cor_ponto_animado = QColor("#facc15")
        self._pen_borda_ponto_animado = QPen(QColor("#0f172a"), 2.0)
        # self._pen_borda_ponto_animado = QPen(QColor("#000000"), 2.5)

        # Estilo de traços
        self._pen_aresta = QPen(
            self._cor_aresta, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        self._pen_aresta_hover = QPen(
            self._cor_aresta_hover, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        self._pen_aresta_sel = QPen(
            self._cor_aresta_selecionado, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        self._pen_aresta_off = QPen(
            self._cor_off, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)

        self._pen_borda_vertice = QPen(QColor("#ffffff"), 2.0)
        self._pen_borda_destaque = QPen(QColor("#ffffff"), 2.6)
        self._pen_borda_sel = QPen(QColor("#ffffff"), 3.0)

        self._pen_texto = QPen(QColor("#000000"))
        self._pen_texto_alg = QPen(self._cor_texto_vertice_subgrafo)
        self._pen_texto_off = QPen(self._cor_texto_vertice_off)

        self._fonte_vertice = QFont("Sans Serif", 10, QFont.Weight.Bold)

        # Controle de arraste e clique
        self._arrastando_vertice: Optional[int] = None
        self._arrastando_aresta: Optional[Tuple[int, int]] = None
        self._vertice_ja_estava_selecionado: bool = False
        self._houve_arraste: bool = False
        self._clique_inicial_x: float = 0.0
        self._clique_inicial_y: float = 0.0
        self._ultimo_x: float = 0.0
        self._ultimo_y: float = 0.0

    # =================================================================
    # 1. CONTROLE DE MODOS E SELEÇÃO
    # =================================================================

    def _calcular_posicao_ponto_animado(self) -> Optional[Tuple[float, float]]:
        """Calcula a posição (x, y) atual do ponto animado a partir do progresso."""
        if self._progresso_animacao is None:
            return None

        vertices = [
            v for v in self._caminho_animavel if v in self.modelo.posicoes]
        if len(vertices) < 2:
            return None

        num_arestas = len(vertices) - 1
        progresso = max(
            0.0, min(float(self._progresso_animacao), float(num_arestas)))

        if progresso >= num_arestas:
            return self.modelo.posicoes.get(vertices[-1])

        idx = int(progresso)
        t = progresso - idx
        u, v = vertices[idx], vertices[idx + 1]
        if u not in self.modelo.posicoes or v not in self.modelo.posicoes:
            return None

        x0, y0 = self.modelo.posicoes[u]
        x1, y1 = self.modelo.posicoes[v]
        return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)

    def _tela_para_grafo(self, pos_tela: QPointF) -> QPointF:
        """Converte uma coordenada do widget (tela) para o espaço do grafo."""
        return (pos_tela - self._offset) / self._zoom

    def definir_cursor_dividir(self, cursor: QCursor) -> None:
        self._cursor_dividir = cursor

    def definir_cursor_simplificar(self, cursor: QCursor) -> None:
        self._cursor_simplificar = cursor

    def definir_cursor(self, modo: str, cursor: QCursor) -> None:
        self._cursores[modo] = cursor

    def _restaurar_cursor_modo(self) -> None:
        """Restaura o cursor padrão correspondente ao modo atual."""
        if self._modo in ("aresta", "poligonal"):
            self.setCursor(Qt.CursorShape.CrossCursor)
            return
        if self._modo in ("selecao"):
            self.unsetCursor()
            return

        cursor = self._cursores.get(self._modo)
        if cursor is not None:
            self.setCursor(cursor)
        else:
            self.unsetCursor()
            return

        # elif self._modo in ("dividir"):
        #     self.setCursor(self._cursores.get(self._modo))
        # elif self._modo in ("simplificar"):
        #     self.setCursor(self._cursor_simplificar)
        # else:
        #     self.unsetCursor()

    def resetar_pan(self) -> None:
        """Volta o deslocamento da câmera do canvas para (0, 0)."""
        self._offset = QPointF(0.0, 0.0)
        self._zoom = 1.0
        self.zoom_alterado.emit(self._zoom)
        self.update()

    def resetar_zoom(self) -> None:
        """Volta o zoom para 100% mantendo o centro atual da visualização."""
        if self._zoom == 1.0:
            return

        centro_tela = QPointF(self.width() / 2.0, self.height() / 2.0)
        pos_grafo_centro = self._tela_para_grafo(centro_tela)

        self._zoom = 1.0
        self.centralizar_grafo()
        percentual = round(self._zoom * 100)
        self.zoom_alterado.emit(self._zoom)
        self.mensagem_status.emit(f"Zoom: {percentual}%", 2000)
        self.update()

    def _proximo_zoom(self, aumentar: bool) -> float:
        if aumentar:
            for nivel in self.NIVEIS_ZOOM:
                if nivel > self._zoom + 1e-6:
                    return nivel
            return self.ZOOM_MAX
        else:
            for nivel in reversed(self.NIVEIS_ZOOM):
                if nivel < self._zoom - 1e-6:
                    return nivel
            return self.ZOOM_MIN

    def _obter_centro_massa(self) -> Optional[QPointF]:
        """Retorna o centro de massa (média das posições) dos vértices do grafo."""
        posicoes = self.modelo.posicoes
        if not posicoes:
            return None

        n = len(posicoes)
        cx = sum(x for x, _ in posicoes.values()) / n
        cy = sum(y for _, y in posicoes.values()) / n
        return QPointF(cx, cy)

    def definir_zoom(self, novo_zoom: float) -> None:
        """Define o zoom usando o centro de massa do grafo como pivô."""
        novo_zoom = max(self.ZOOM_MIN, min(self.ZOOM_MAX, novo_zoom))
        if abs(novo_zoom - self._zoom) < 1e-6:
            return

        centro_tela = QPointF(self.width() / 2.0, self.height() / 2.0)
        pivo_grafo = self._obter_centro_massa()
        if pivo_grafo is None:
            pivo_tela = centro_tela
            pivo_grafo = self._tela_para_grafo(pivo_tela)
        else:
            pivo_tela = self._offset + pivo_grafo * self._zoom

        self._zoom = novo_zoom
        self._offset = pivo_tela - pivo_grafo * self._zoom
        self.zoom_alterado.emit(self._zoom)
        self.update()

    def zoom_in(self,  fator_centralizacao: float = 0.25) -> None:
        """Aumenta o zoom usando o centro de massa do grafo como pivô."""

        if not self.modelo.grafo:
            return

        novo_zoom = self._proximo_zoom(aumentar=True)
        if novo_zoom == self._zoom:
            return

        pivo_grafo = self._obter_centro_massa()
        centro_tela = QPointF(self.width() / 2.0, self.height() / 2.0)
        if pivo_grafo is None:
            novo_pivo_tela = centro_tela
            pivo_grafo = self._tela_para_grafo(novo_pivo_tela)
        else:
            pivo_tela = self._offset + pivo_grafo * self._zoom
            novo_pivo_tela = pivo_tela + \
                (centro_tela - pivo_tela) * fator_centralizacao

        self._zoom = novo_zoom
        self._offset = novo_pivo_tela - pivo_grafo * self._zoom
        self.update()
        percentual = round(self._zoom * 100)
        self.mensagem_status.emit(f"Zoom: {percentual}%", 2000)
        self.zoom_alterado.emit(self._zoom)

    def zoom_out(self, fator_centralizacao: float = 0.25) -> None:
        """Diminui o zoom usando o centro de massa do grafo como pivô."""
        if not self.modelo.grafo:
            return

        novo_zoom = self._proximo_zoom(aumentar=False)
        if novo_zoom == self._zoom:
            return

        pivo_grafo = self._obter_centro_massa()
        centro_tela = QPointF(self.width() / 2.0, self.height() / 2.0)
        if pivo_grafo is None:
            # Se o grafo estiver vazio, usa o centro da tela como fallback
            novo_pivo_tela = centro_tela
            pivo_grafo = self._tela_para_grafo(novo_pivo_tela)
        else:
            pivo_tela = self._offset + pivo_grafo * self._zoom
            novo_pivo_tela = pivo_tela + \
                (centro_tela - pivo_tela) * fator_centralizacao

        self._zoom = novo_zoom
        self._offset = novo_pivo_tela - pivo_grafo * self._zoom
        self.update()
        percentual = round(self._zoom * 100)
        self.mensagem_status.emit(f"Zoom: {percentual}%", 2000)
        self.zoom_alterado.emit(self._zoom)

    def centralizar_grafo(self) -> None:
        """Ajusta apenas o offset do pan para centralizar o grafo no canvas."""
        if not self.modelo.posicoes:
            self.resetar_pan()
            return

        xs = [x for x, _ in self.modelo.posicoes.values()]
        ys = [y for _, y in self.modelo.posicoes.values()]

        centro_grafo_x = (min(xs) + max(xs)) / 2.0
        centro_grafo_y = (min(ys) + max(ys)) / 2.0

        centro_canvas_x = self.width() / 2.0
        centro_canvas_y = self.height() / 2.0

        self._offset = QPointF(
            centro_canvas_x - centro_grafo_x * self._zoom,
            centro_canvas_y - centro_grafo_y * self._zoom,
        )
        self.update()

    def ajustar_ao_canvas(self, margem: float = 10.0) -> None:
        """Ajusta o zoom e o offset para o grafo preencher o canvas com margem fixa."""
        posicoes = self.modelo.posicoes
        if not posicoes:
            return

        xs = [x for x, _ in posicoes.values()]
        ys = [y for _, y in posicoes.values()]

        # Considera o raio do vértice para que as bordas dos círculos respeitem a margem
        raio = getattr(self, "RAIO_VERTICE", 20.0)
        min_x, max_x = min(xs) - raio, max(xs) + raio
        min_y, max_y = min(ys) - raio, max(ys) + raio

        largura_grafo = max_x - min_x
        altura_grafo = max_y - min_y

        largura_util = max(1.0, self.width() - 2 * margem)
        altura_util = max(1.0, self.height() - 2 * margem)

        # Escolhe o menor fator para caber tanto na horizontal quanto na vertical
        zoom_x = largura_util / largura_grafo if largura_grafo > 0 else self.ZOOM_MAX
        zoom_y = altura_util / altura_grafo if altura_grafo > 0 else self.ZOOM_MAX

        novo_zoom = max(self.ZOOM_MIN, min(self.ZOOM_MAX, min(zoom_x, zoom_y)))

        # Centraliza o centro da caixa envolvente no canvas
        centro_grafo_x = (min_x + max_x) / 2.0
        centro_grafo_y = (min_y + max_y) / 2.0

        self._zoom = novo_zoom
        self._offset = QPointF(
            self.width() / 2.0 - centro_grafo_x * self._zoom,
            self.height() / 2.0 - centro_grafo_y * self._zoom,
        )

        self.zoom_alterado.emit(self._zoom)
        self.update()

    def definir_modo(self, modo: str, _preservar_retorno_ctrl_a: bool = False) -> None:
        """Define o modo de interação do canvas ('vertice' ou 'aresta' ou 'poligonal' ou 'simplificar' ou 'dividir')."""

        if modo not in ("selecao", "vertice", "aresta", "poligonal", "simplificar", "dividir"):
            raise ValueError(f"Modo inválido: {modo}")

        if not _preservar_retorno_ctrl_a:
            self._modo_anterior_selecao_tudo = None

        if self._modo == modo:
            return

        self._modo = modo
        self.modo_selecao = (modo == "selecao")
        self.modo_vertice = (modo == "vertice")
        self.modo_aresta = (modo == "aresta")
        self.modo_poligonal = (modo == "poligonal")
        self.modo_simplificar = (modo == "simplificar")
        self.modo_dividir = (modo == "dividir")

        self._origem_aresta = None
        self._ultimo_vertice_poligonal = None
        self._pos_mouse_poligonal = None
        self._origem_aresta_recem_criada = False
        self._origem_poligonal_recem_criada = False
        self._fazendo_pan = False
        self._pan_moveu = False
        self.limpar_selecao()

        if modo == "selecao":
            definir_mensagem_principal(Mensagem.MODO_SELECAO)
        elif modo == "aresta":
            definir_mensagem_principal(Mensagem.MODO_ARESTA)
        elif modo == "poligonal":
            definir_mensagem_principal(Mensagem.MODO_POLIGONAL)
        elif modo == "simplificar":
            definir_mensagem_principal(Mensagem.MODO_SIMPLIFICAR)
        elif modo == "dividir":
            definir_mensagem_principal(Mensagem.MODO_DIVIDIR)
        else:
            definir_mensagem_principal(Mensagem.MODO_VERTICE)

        self._restaurar_cursor_modo()
        self.modo_alterado.emit(self._modo)
        self.update()

    def limpar_selecao(self) -> None:
        self._vertices_selecionados.clear()
        self._arestas_selecionadas.clear()

    def selecionar_tudo(self) -> None:
        """Muda para o modo Seleção, seleciona todo o grafo e guarda o modo anterior para retorno."""
        if self.modelo.grafo.number_of_nodes() == 0:
            self.mensagem_status.emit("O grafo está vazio.", 2000)
            return

        # Guarda o modo atual apenas na primeira ativação (evita sobrescrever se apertar Ctrl+A duas vezes)
        if self._modo_anterior_selecao_tudo is None and self._modo != "selecao":
            self._modo_anterior_selecao_tudo = self._modo

        if self._modo != "selecao":
            self.definir_modo("selecao", _preservar_retorno_ctrl_a=True)

        self._vertices_selecionados = set(self.modelo.grafo.nodes())
        self._arestas_selecionadas = {
            (min(u, v), max(u, v)) for u, v in self.modelo.grafo.edges()
        }
        if self._vertices_selecionados:
            self.mensagem_status.emit(
                f"Selecionados: {len(self._vertices_selecionados)} vértice(s) e {len(self._arestas_selecionadas)} aresta(s). Pressione Del para excluir ou ESC para cancelar a seleção.", 0
            )
        self.update()

    def limpar_cores_e_destaques(self) -> None:
        """Limpa destaques visuais de algoritmos e a seleção atual."""
        self.limpar_selecao()
        self.limpar_destaques_algoritmos()
        self.update()

    def obter_vertices_selecionados(self) -> List[int]:
        return sorted(self._vertices_selecionados)

    def _prioridade_aresta(self, u: int, v: int) -> int:
        aresta_norm = (min(u, v), max(u, v))
        if self._aresta_hover in ((u, v), (v, u), aresta_norm):
            return 3  # Topo absoluto entre as arestas
        cor_alg = self._cores_arestas_alg.get(aresta_norm)
        if aresta_norm in self._arestas_selecionadas_alg or (
            cor_alg is not None and cor_alg != self._cor_aresta_off
        ):
            return 2  # Acima das arestas normais e apagadas
        if aresta_norm in self._arestas_selecionadas:
            return 1  # Acima das normais
        return 0      # Ordem padrão (e arestas "off")

    # =================================================================
    # 2. OPERAÇÕES NO GRAFO
    # =================================================================
        # with self._com_undo("Adicionar vértice"):
        #     self.modelo.adicionar_vertice(x, y)

    def criar_vertice(self, x: float, y: float, notificar_status: bool = True) -> int:

        with self._com_undo("Adicionar vértice"):
            vid = self.modelo.adicionar_vertice(x, y)
        # vid = self.modelo.adicionar_vertice(x, y)
        self.grafo_alterado.emit()
        self.update()
        if notificar_status:
            notificar_sequencia(Mensagem.VERTICE_CRIADO, self._mensagem_do_modo(), params_temp={
                "vid": vid, "x": x, "y": y})
        return vid

    def criar_aresta(self, u: int, v: int) -> bool:
        with self._com_undo("Adicionar aresta"):
            criada = self.modelo.adicionar_aresta(u, v)
        if criada:
            self.grafo_alterado.emit()
            self.update()
            notificar_sequencia(
                Mensagem.ARESTA_CRIADA, self._mensagem_do_modo(), params_temp={"u": u, "v": v})
        # todo: se aresta já existe, arrumar status bar para msg temp.
        return criada

    def excluir_selecionados(self) -> None:
        if not self._vertices_selecionados and not self._arestas_selecionadas:
            return

        with self._com_undo("Excluir selecionados"):
            # 1. Remove arestas selecionadas primeiro (que ainda existam)
            for u, v in list(self._arestas_selecionadas):
                if self.modelo.grafo.has_edge(u, v):
                    self.modelo.remover_aresta(u, v)

            # 2. Remove vértices selecionados (o NetworkX remove arestas incidentes automaticamente)
            for vid in list(self._vertices_selecionados):
                if self._origem_aresta == vid:
                    self._origem_aresta = None
                if vid in self.modelo.grafo:
                    self.modelo.remover_vertice(vid)

        self.limpar_selecao()
        self._vertice_hover = None
        self._aresta_hover = None
        self._origem_aresta_recem_criada = False

        # Reinicia completamente o modelo (incluindo o contador de IDs) se o grafo ficou vazio
        if self.modelo.grafo.number_of_nodes() == 0:
            self.modelo.limpar()
            self.limpar_destaques_algoritmos()
            self.mensagem_status.emit(
                "Grafo deletado.", 3000)

        self.grafo_alterado.emit()
        self.update()

    def limpar_tudo(self) -> None:
        self.modelo.limpar()
        self.reconstruir_do_modelo()

    def reconstruir_do_modelo(self, resetar_camera: bool = True) -> None:
        """Reconstrói a visualização do grafo a partir do modelo."""
        self._origem_aresta = None
        self._vertice_hover = None
        self._aresta_hover = None
        self._origem_aresta_recem_criada = False
        self.limpar_selecao()
        self.limpar_destaques_algoritmos()
        if resetar_camera:
            self.resetar_pan()
            self.resetar_zoom()
        self.grafo_alterado.emit()
        self.update()

    def aplicar_layout(self, nome: str) -> None:
        """Reposiciona os vértices com o layout escolhido, preservando seleção e destaques."""
        g = self.modelo.grafo
        if g.number_of_nodes() == 0:
            self.mensagem_status.emit(
                "Não há vértices para reorganizar.", 3000)
            return

        try:
            pos_nx = LAYOUTS[nome](g)
        except (ValueError, nx.NetworkXException) as exc:
            self.mensagem_status.emit(
                f"Não foi possível aplicar o layout '{nome}': {exc}", 5000)
            return

        # bug: não corrigiu ainda, fica estranho o zoom e centralizar
        pos = normalizar_layout(
            pos_nx,
            largura=float(max(400, self.width())),
            altura=float(max(300, self.height())))

        # pos = {
        #     vid: (
        #         (x - self._offset.x()) / self._zoom,
        #         (y - self._offset.y()) / self._zoom,
        #     )
        #     for vid, (x, y) in pos_tela.items()
        # }

        self.animar_para_layout(pos, duracao_ms=500)

        self.mensagem_status.emit(f"Layout '{nome}' aplicado.", 3000)

    # =================================================================
    # 3. ALGORITMOS VISUAIS
    # =================================================================

    def limpar_destaques_algoritmos(self) -> None:
        self.parar_animacao_caminho()
        self._definir_caminho_animavel([])
        self._cores_vertices_alg.clear()
        self._cores_arestas_alg.clear()
        self.update()
        notificar(self._mensagem_do_modo())

    def destacar_arestas_on_off(self, arestas: List[Tuple[int, int]]) -> None:
        self.limpar_selecao()
        self.limpar_destaques_algoritmos()

        arestas_norm = {(min(u, v), max(u, v)) for u, v in arestas}

        # 1. Apaga todos os vértices (inclusive isolados) e todas as arestas
        for vid in self.modelo.grafo.nodes():
            self._cores_vertices_alg[vid] = self._cor_vertice_off

        for u, v in self.modelo.grafo.edges():
            chave = (min(u, v), max(u, v))
            if chave in arestas_norm:
                self._cores_arestas_alg[chave] = self._cor_aresta_alg
                self._cores_vertices_alg[u] = self._cor_vertice_alg
                self._cores_vertices_alg[v] = self._cor_vertice_alg
            else:
                self._cores_arestas_alg[chave] = self._cor_aresta_off

        self.update()

    def destacar_particoes(self, particao_a: List[int], particao_b: List[int]) -> None:
        """Pinta os vértices de cada partição com cores distintas."""
        self.limpar_destaques_algoritmos()
        self.limpar_selecao()

        cor_particao_a = QColor("#38bdf8")  # Azul claro
        cor_particao_b = QColor("#fbbf24")  # Âmbar / Amarelo

        for vid in particao_a:
            self._cores_vertices_alg[vid] = cor_particao_a
        for vid in particao_b:
            self._cores_vertices_alg[vid] = cor_particao_b

        self.update()

    def destacar_caminho_minimo(self, caminho: List[int]) -> None:
        arestas_caminho = [
            (caminho[i], caminho[i + 1]) for i in range(len(caminho) - 1)
        ]
        self.destacar_arestas_on_off(arestas_caminho)
        # Destaca apenas os extremos do caminho (início e fim)
        self._cores_vertices_alg[caminho[0]] = self._cor_extremos
        self._cores_vertices_alg[caminho[-1]] = self._cor_extremos
        self._definir_caminho_animavel(caminho)
        self.update()

    def destacar_caminho_maximo(self, caminho: List[int]) -> None:
        arestas_caminho = [
            (caminho[i], caminho[i + 1]) for i in range(len(caminho) - 1)
        ]
        self.destacar_arestas_on_off(arestas_caminho)
        # Destaca apenas os extremos do caminho (início e fim)
        self._cores_vertices_alg[caminho[0]] = self._cor_extremos
        self._cores_vertices_alg[caminho[-1]] = self._cor_extremos
        self._definir_caminho_animavel(caminho)
        self.update()

    def destacar_componentes_conexas(self, componentes: List[List[int]]) -> None:
        self.limpar_destaques_algoritmos()
        total = len(componentes)
        if total == 0:
            return
        for idx, comp in enumerate(componentes):
            hue = int((idx * 360) / max(1, total)) % 360
            vertice_color = QColor.fromHsl(hue, 210, 180)
            edge_color = QColor.fromHsl(hue, 210, 80)
            for vid in comp:
                self._cores_vertices_alg[vid] = vertice_color
            for i in range(len(comp)):
                for j in range(i + 1, len(comp)):
                    aresta = (min(comp[i], comp[j]), max(comp[i], comp[j]))
                    if self.modelo.grafo.has_edge(comp[i], comp[j]):
                        self._cores_arestas_alg[aresta] = edge_color
        self.update()

    def destacar_pontes(self, pontes: List[Tuple[int, int]]) -> None:
        self.destacar_arestas_on_off(pontes)
        self.update()

    def destacar_arvore_geradora(self, arvore: List[Tuple[int, int]]) -> None:
        self.destacar_arestas_on_off(arvore)
        self.update()

    def destacar_ciclo_hamiltoniano(self) -> None:
        """Destaca o ciclo hamiltoniano armazenado no cache do modelo."""
        res = self.modelo.resultado_hamiltoniano

        if self.modelo.grafo.number_of_nodes() == 0:
            self.mensagem_status.emit("O grafo está vazio.", 3000)
            return

        if res["tem_ciclo"] is None:
            self.mensagem_status.emit(
                "Ciclo Hamiltoniano indeterminado (limite de operações atingido).", 4000
            )
            return

        if not res["tem_ciclo"] or not res["ciclo_arestas"]:
            self.limpar_destaques_algoritmos()
            self.mensagem_status.emit(
                "O grafo não possui Ciclo Hamiltoniano.", 3000
            )
            return

        self.destacar_arestas_on_off(res["ciclo_arestas"])
        self._definir_caminho_animavel(res['ciclo_vertices'])
        self.update()
        seq = " → ".join(map(str, res["ciclo_vertices"]))
        self.mensagem_status.emit(f"Ciclo Hamiltoniano: {seq}", 0)

    def destacar_ciclo_euleriano(self) -> None:
        """Destaca o ciclo euleriano armazenado no cache do modelo."""

        if self.modelo.grafo.number_of_nodes() == 0:
            self.mensagem_status.emit("O grafo está vazio.", 3000)
            return

        vertices = self.modelo.eulerian_cycle

        if not vertices:
            self.limpar_destaques_algoritmos()
            self.mensagem_status.emit(
                "O grafo não possui Ciclo Euleriano.", 3000
            )
            return

        self.destacar_arestas_on_off(vertices)
        self.animar_caminho_destacado(vertices)
        self.update()

        seq = " → ".join(map(str, self.modelo.eulerian_cycle))
        self.mensagem_status.emit(f"Ciclo euleriano: {seq}", 0)

    def destacar_caminho_hamiltoniano(self) -> None:
        """Destaca o caminho hamiltoniano armazenado no cache do modelo."""
        res = self.modelo.resultado_hamiltoniano

        if self.modelo.grafo.number_of_nodes() == 0:
            self.mensagem_status.emit("O grafo está vazio.", 3000)
            return

        if res["tem_caminho"] is None:
            self.mensagem_status.emit(
                "Caminho Hamiltoniano indeterminado (limite de operações atingido).", 4000
            )
            return

        if not res["tem_caminho"]:
            self.limpar_destaques_algoritmos()
            self.mensagem_status.emit(
                "O grafo não possui Caminho Hamiltoniano.", 3000
            )
            return

        vertices = res["caminho_vertices"]

        # Caso trivial: grafo com apenas 1 vértice (caminho sem arestas)
        if not res["caminho_arestas"]:
            v0 = res["caminho_vertices"][0]
            self.limpar_selecao()
            self.limpar_destaques_algoritmos()
            self._cores_vertices_alg[v0] = self._cor_vertice_alg
            self.update()
            self.mensagem_status.emit(f"Caminho Hamiltoniano: {v0}", 0)
            return

        self.destacar_arestas_on_off(res["caminho_arestas"])

        # Destaca apenas os extremos do caminho (início e fim)
        self._cores_vertices_alg[vertices[0]] = self._cor_extremos
        self._cores_vertices_alg[vertices[-1]] = self._cor_extremos

        self._definir_caminho_animavel(vertices)
        self.update()

        seq = " → ".join(map(str, res["caminho_vertices"]))
        self.mensagem_status.emit(f"Caminho Hamiltoniano: {seq}", 0)

    def destacar_caminho_euleriano(self) -> None:
        """Destaca o caminho euleriano, se houver."""

        if self.modelo.grafo.number_of_nodes() == 0:
            self.mensagem_status.emit("O grafo está vazio.", 3000)
            return

        vertices = self.modelo.eulerian_path

        if not vertices:
            self.limpar_destaques_algoritmos()
            self.mensagem_status.emit(
                "O grafo não possui Caminho Euleriano.", 3000
            )
            return

        self.destacar_arestas_on_off(vertices)

        # Destaca apenas os extremos do caminho (início e fim)
        self._cores_vertices_alg[vertices[0][0]] = self._cor_extremos
        self._cores_vertices_alg[vertices[-1][1]] = self._cor_extremos

        self._definir_caminho_animavel(
            [u for u, v in vertices] + [vertices[-1][1]])
        self.update()

        seq = " → ".join(map(str, vertices))
        self.mensagem_status.emit(f"Caminho euleriano: {seq}", 0)

    def destacar_subgrafo_nao_planar(self) -> None:
        """Destaca as arestas do subgrafo de Kuratowski (se não planar)."""

        arestas_kuratowski = getattr(self.modelo, "sub_grafo_nao_planar", None)

        if not arestas_kuratowski:
            self.mensagem_status.emit(
                "O grafo atual é planar (nenhum subgrafo de Kuratowski).", 3000)
            return

        self.destacar_arestas_on_off(arestas_kuratowski)
        self.update()

        self.mensagem_status.emit(
            f"Subgrafo não planar destacado: {self.modelo.kuratowski}", 5000)

    # =================================================================
    # 3.1 Animação de Caminhos
    # =================================================================

    def _definir_caminho_animavel(self, vertices: List[int]) -> None:
        """Registra um caminho (com pelo menos 2 vértices) para animação com o botão Play."""
        self._caminho_animavel = list(vertices) if len(vertices) >= 2 else []
        self.caminho_animavel_alterado.emit(bool(self._caminho_animavel))

    def parar_animacao_caminho(self) -> None:
        """Interrompe a animação do ponto no caminho, se estiver rodando ou pausada."""
        if self._animacao_caminho is not None:
            self._animacao_caminho.stop()
            self._animacao_caminho = None
        if self._progresso_animacao is not None:
            self._progresso_animacao = None
            self.update()
        self.animacao_estado_alterado.emit("parada")

    def alternar_play_pause_caminho(self, ms_por_aresta: int = 650) -> None:
        """Alterna entre iniciar, pausar e retomar a animação do caminho destacado."""
        if self._animacao_caminho is not None:
            estado = self._animacao_caminho.state()
            if estado == QAbstractAnimation.State.Running:
                self._animacao_caminho.pause()
                self.animacao_estado_alterado.emit("pausada")
                return
            if estado == QAbstractAnimation.State.Paused:
                self._animacao_caminho.resume()
                self.animacao_estado_alterado.emit("tocando")
                return

        self.animar_caminho_destacado(ms_por_aresta)

    def animar_caminho_destacado(self, ms_por_aresta: int = 650) -> None:
        """Anima um ponto percorrendo as arestas do caminho atualmente destacado."""
        vertices = [
            v for v in self._caminho_animavel if v in self.modelo.posicoes]
        if len(vertices) < 2:
            self.mensagem_status.emit(
                "Nenhum caminho destacado para animar.", 3000
            )
            return

        # todo: decidir se usa tempo constante para o grafo todo ou para cada aresta
        ms_por_aresta = max(50, int(ms_por_aresta)) if not isinstance(
            ms_por_aresta, bool) else 650

        # ms_por_aresta = int(3000 / (len(vertices)-1))

        self.parar_animacao_caminho()

        num_arestas = len(vertices) - 1
        animacao = QVariantAnimation(self)
        animacao.setDuration(num_arestas * ms_por_aresta)
        animacao.setStartValue(0.0)
        animacao.setEndValue(float(num_arestas))
        # Velocidade constante em cada aresta fica mais clara para acompanhar o percurso
        # todo: Testar outras velocidades
        animacao.setEasingCurve(QEasingCurve.Type.Linear)

        def _atualizar_frame(progresso: float) -> None:
            self._progresso_animacao = float(progresso)
            self.update()

        def _ao_finalizar() -> None:
            self._animacao_caminho = None
            self._progresso_animacao = None
            self.animacao_estado_alterado.emit("parada")
            self.update()

        animacao.valueChanged.connect(_atualizar_frame)
        animacao.finished.connect(_ao_finalizar)

        self._animacao_caminho = animacao
        self._progresso_animacao = 0.0
        self.animacao_estado_alterado.emit("tocando")
        self.update()
        animacao.start()

    # =================================================================
    # 4. DETECÇÃO GEOMÉTRICA
    # =================================================================

    @staticmethod
    def _distancia_ponto_segmento(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 == 0:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def _obter_vertice_em(self, x: float, y: float) -> Optional[int]:
        for vid in reversed(self.modelo.vertices_ordenados()):
            vx, vy = self.modelo.posicoes[vid]
            if math.hypot(x - vx, y - vy) <= self.RAIO_VERTICE:
                return vid
        return None

    def _obter_aresta_em(self, x: float, y: float) -> Optional[Tuple[int, int]]:
        aresta_mais_proxima: Optional[Tuple[int, int]] = None
        raio = self.TOLERANCIA_ARESTA
        for u, v in self.modelo.grafo.edges():
            ax, ay = self.modelo.posicoes[u]
            bx, by = self.modelo.posicoes[v]
            dist = self._distancia_ponto_segmento(x, y, ax, ay, bx, by)
            if dist <= raio:
                raio = dist
                aresta_mais_proxima = (min(u, v), max(u, v))
        return aresta_mais_proxima

    def _obter_vertices_para_mover(self) -> set[int]:
        """Retorna o conjunto único de vértices que devem se mover juntos."""
        vertices = set(self._vertices_selecionados)
        for u, v in self._arestas_selecionadas:
            vertices.add(u)
            vertices.add(v)
        return vertices

    # =================================================================
    # 5. RENDERIZAÇÃO (COM DESTAQUE DE VIZINHANÇA)
    # =================================================================

    def _calcular_bounding_box(self, margem: float = 24.0) -> Optional[QRectF]:
        """Retorna a caixa envolvente do grafo em coordenadas do modelo, com margem."""
        posicoes = self.modelo.posicoes
        if not posicoes:
            return None

        xs = [x for x, _ in posicoes.values()]
        ys = [y for _, y in posicoes.values()]
        r = self.RAIO_VERTICE

        min_x = min(xs) - r - margem
        min_y = min(ys) - r - margem
        max_x = max(xs) + r + margem
        max_y = max(ys) + r + margem

        return QRectF(min_x, min_y, max_x - min_x, max_y - min_y)

    def _desenhar_grafo(self, painter: QPainter, incluir_hover: bool = True) -> None:
        """Desenha arestas e vértices com as cores atuais."""
        vizinhos_hover: Set[int] = set()
        if incluir_hover and self._vertice_hover is not None and self._vertice_hover in self.modelo.grafo:
            vizinhos_hover = set(
                self.modelo.grafo.neighbors(self._vertice_hover))

        arestas_ordenadas = sorted(
            self.modelo.grafo.edges(),
            key=lambda e: self._prioridade_aresta(e[0], e[1])
        )

        # 1. Arestas
        for u, v in arestas_ordenadas:
            chave = (min(u, v), max(u, v))
            ax, ay = self.modelo.posicoes[u]
            bx, by = self.modelo.posicoes[v]

            incidente_no_hover = (
                incluir_hover
                and self._vertice_hover is not None
                and (u == self._vertice_hover or v == self._vertice_hover)
            )

            if chave in self._arestas_selecionadas:
                painter.setPen(self._pen_aresta_sel)
            elif incluir_hover and (self._aresta_hover == chave or incidente_no_hover):
                painter.setPen(self._pen_aresta_hover)
            elif chave in self._cores_arestas_alg:
                pen_alg = QPen(
                    self._cores_arestas_alg[chave],
                    4.5,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
                painter.setPen(pen_alg)
            else:
                painter.setPen(self._pen_aresta)

            painter.drawLine(QPointF(ax, ay), QPointF(bx, by))

        # 2. Vértices
        painter.setFont(self._fonte_vertice)
        r = self.RAIO_VERTICE
        diametro = r * 2

        for vid in self.modelo.vertices_ordenados():
            vx, vy = self.modelo.posicoes[vid]
            rect = QRectF(vx - r, vy - r, diametro, diametro)

            if self._origem_aresta == vid:
                painter.setBrush(self._cor_origem_aresta)
                painter.setPen(self._pen_borda_sel)
            elif self._ultimo_vertice_poligonal == vid:
                painter.setBrush(self._cor_poligonal)
                painter.setPen(self._pen_borda_sel)
            elif vid in self._vertices_selecionados:
                painter.setBrush(self._cor_selecionado)
                painter.setPen(self._pen_borda_sel)
            elif incluir_hover and self._vertice_hover == vid:
                painter.setBrush(self._cor_vertice_hover)
                painter.setPen(self._pen_borda_destaque)
            elif incluir_hover and vid in vizinhos_hover:
                painter.setBrush(self._cor_vertice_vizinho)
                painter.setPen(self._pen_borda_destaque)
            elif vid in self._cores_vertices_alg:
                painter.setBrush(self._cores_vertices_alg[vid])
                painter.setPen(self._pen_borda_vertice)
            else:
                painter.setBrush(self._cor_vertice)
                painter.setPen(self._pen_borda_vertice)

            painter.drawEllipse(rect)

            painter.setPen(self._pen_texto)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(vid))

    def exportar_svg(self, caminho_arquivo: str, margem: float = 24.0) -> bool:
        """Exporta o grafo atual para um arquivo SVG limpo, limitado ao bounding box."""
        bbox = self._calcular_bounding_box(margem=margem)
        if bbox is None:
            return False

        largura = max(1, int(math.ceil(bbox.width())))
        altura = max(1, int(math.ceil(bbox.height())))

        gerador = QSvgGenerator()
        gerador.setFileName(caminho_arquivo)
        gerador.setSize(QSize(largura, altura))
        gerador.setViewBox(QRectF(0.0, 0.0, float(largura), float(altura)))
        gerador.setTitle("Grafo")
        gerador.setDescription(f"Grafo exportado pelo {info_app.NOME}")

        painter = QPainter()
        if not painter.begin(gerador):
            return False

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # cor do fundo
        # painter.fillRect(QRectF(0.0, 0.0, largura, altura), self._cor_fundo)

        # Translada para que o canto superior esquerdo do bounding box fique em (0, 0)
        painter.translate(-bbox.left(), -bbox.top())

        self._desenhar_grafo(painter, incluir_hover=False)

        painter.end()
        return True

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.centralizar_grafo()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(0, 0, self.width(), self.height(), self._cor_fundo)

        # 0. Grade retangular de fundo (opcional)
        if self._mostrar_grade:
            largura = self.width()
            altura = self.height()
            passo = self.TAMANHO_GRADE

            # Linhas verticais
            for idx, x in enumerate(range(0, largura + 1, passo)):
                painter.setPen(self._pen_grade_destaque if idx %
                               5 == 0 else self._pen_grade)
                painter.drawLine(x, 0, x, altura)

            # Linhas horizontais
            for idx, y in enumerate(range(0, altura + 1, passo)):
                painter.setPen(self._pen_grade_destaque if idx %
                               5 == 0 else self._pen_grade)
                painter.drawLine(0, y, largura, y)

        painter.save()
        painter.translate(self._offset)
        painter.scale(self._zoom, self._zoom)

        # Obtém vizinhos do vértice atualmente sob o cursor
        vizinhos_hover: Set[int] = set()
        if self._vertice_hover is not None and self._vertice_hover in self.modelo.grafo:
            vizinhos_hover = set(
                self.modelo.grafo.neighbors(self._vertice_hover))

        # Ordenando arestas
        self.arestas_ordenadas = sorted(
            self.modelo.grafo.edges(),
            key=lambda e: self._prioridade_aresta(e[0], e[1])
        )

        self._desenhar_grafo(painter, incluir_hover=True)

        # # 1. Arestas
        # for u, v in self.arestas_ordenadas:
        #     chave = (min(u, v), max(u, v))
        #     ax, ay = self.modelo.posicoes[u]
        #     bx, by = self.modelo.posicoes[v]

        #     # aresta uv incide no vértice hover?
        #     incidente_no_hover = (
        #         self._vertice_hover is not None and (
        #             u == self._vertice_hover or v == self._vertice_hover)
        #     )

        #     if chave in self._arestas_selecionadas:
        #         painter.setPen(self._pen_aresta_sel)
        #     elif self._aresta_hover == chave or incidente_no_hover:
        #         painter.setPen(self._pen_aresta_hover)
        #     elif chave in self._cores_arestas_alg:
        #         pen_alg = QPen(
        #             self._cores_arestas_alg[chave], 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        #         painter.setPen(pen_alg)
        #     else:
        #         painter.setPen(self._pen_aresta)

        #     painter.drawLine(int(ax), int(ay), int(bx), int(by))

        # # 2. Vértices
        # painter.setFont(self._fonte_vertice)
        # r = self.RAIO_VERTICE
        # diametro = r * 2

        # for vid in self.modelo.vertices_ordenados():
        #     vx, vy = self.modelo.posicoes[vid]
        #     x_esq = int(vx - r)
        #     y_topo = int(vy - r)

        #     if self._origem_aresta == vid:
        #         painter.setBrush(self._cor_origem_aresta)
        #         painter.setPen(self._pen_borda_sel)
        #     elif self._ultimo_vertice_poligonal == vid:
        #         painter.setBrush(self._cor_poligonal)
        #         painter.setPen(self._pen_borda_sel)
        #     elif vid in self._vertices_selecionados:
        #         painter.setBrush(self._cor_selecionado)
        #         painter.setPen(self._pen_borda_sel)
        #     elif self._vertice_hover == vid:
        #         painter.setBrush(self._cor_vertice_hover)
        #         painter.setPen(self._pen_borda_destaque)
        #     elif vid in vizinhos_hover:
        #         painter.setBrush(self._cor_vertice_vizinho)
        #         painter.setPen(self._pen_borda_destaque)
        #     elif vid in self._cores_vertices_alg:
        #         painter.setBrush(self._cores_vertices_alg[vid])
        #         painter.setPen(self._pen_borda_vertice)
        #     else:
        #         painter.setBrush(self._cor_vertice)
        #         painter.setPen(self._pen_borda_vertice)

        #     painter.drawEllipse(x_esq, y_topo, diametro, diametro)

        #     painter.setPen(self._pen_texto)
        #     painter.drawText(x_esq, y_topo, diametro, diametro,
        #                      Qt.AlignmentFlag.AlignCenter, str(vid))

        # 3. Ponto animado percorrendo o caminho destacado
        pos_ponto = self._calcular_posicao_ponto_animado()
        if pos_ponto is not None:
            px, py = pos_ponto
            raio_ponto = self.RAIO_VERTICE // 2
            painter.setBrush(self._cor_ponto_animado)
            painter.setPen(self._pen_borda_ponto_animado)
            painter.drawEllipse(
                int(round(px - raio_ponto)),
                int(round(py - raio_ponto)),
                raio_ponto * 2,
                raio_ponto * 2,
            )

        painter.restore()
        painter.end()

    # =================================================================
    # 6. EVENTOS DE MOUSE E TECLADO
    # =================================================================

    def wheelEvent(self, event) -> None:
        angulo = event.angleDelta().y()
        if angulo == 0:
            return

        pos_tela = event.position()
        pos_grafo_antes = self._tela_para_grafo(pos_tela)

        fator = self.FATOR_ZOOM if angulo > 0 else 1.0 / self.FATOR_ZOOM
        novo_zoom = max(self.ZOOM_MIN, min(self.ZOOM_MAX, self._zoom * fator))

        if novo_zoom == self._zoom:
            return

        self._zoom = novo_zoom
        self._offset = pos_tela - pos_grafo_antes * self._zoom
        self.update()
        self.zoom_alterado.emit(self._zoom)
        event.accept()

    def _tratar_clique_vazio(self, x: float, y: float) -> None:
        """Executa a ação de clique simples no vazio (sem arraste/pan) para o modo atual."""
        # MODO SELEÇÃO
        if self._modo == "selecao":
            self.limpar_selecao()
            if self._modo_anterior_selecao_tudo is not None:
                modo_voltar = self._modo_anterior_selecao_tudo
                self._modo_anterior_selecao_tudo = None
                self.definir_modo(modo_voltar)
            else:
                self._mostrar_mensagem_do_modo()
                self.update()
            return

        # MODO ARESTA
        if self.modo_aresta:
            if self._origem_aresta is None:
                new_v = self.criar_vertice(x, y, notificar_status=False)
                self._vertice_hover = new_v
                self.vertice_hover_alterado.emit(new_v)
                self._origem_aresta = new_v
                self._origem_aresta_recem_criada = True
                self.mensagem_status.emit(
                    f"Origem: vértice {self._origem_aresta}. Clique no vértice de destino (ou no vazio para criar um).", 0
                )
            else:
                destino = self.criar_vertice(x, y, notificar_status=False)
                criada = self.criar_aresta(self._origem_aresta, destino)
                if criada:
                    self.mensagem_status.emit(
                        f"Aresta {{{self._origem_aresta}, {destino}}} criada.", 0)
                else:
                    self.mensagem_status.emit(
                        f"Aresta {{{self._origem_aresta}, {destino}}} já existe.", 0)
                self._origem_aresta = None
                self._origem_aresta_recem_criada = False
                self._vertice_hover = destino
                self.vertice_hover_alterado.emit(destino)
            self.update()
            return

        # MODO POLIGONAL
        if self.modo_poligonal:
            if self._ultimo_vertice_poligonal is None:
                vid = self.criar_vertice(x, y, notificar_status=False)
                self._vertice_hover = vid
                self.vertice_hover_alterado.emit(vid)
                self._origem_poligonal_recem_criada = True
                self._ultimo_vertice_poligonal = vid
                self._pos_mouse_poligonal = (x, y)
                self.mensagem_status.emit(
                    f"Poligonal iniciada no vértice {vid}. Clique no próximo ponto ou pressione Enter para finalizar.", 0
                )
            else:
                destino = self.criar_vertice(x, y, notificar_status=False)
                criada = self.criar_aresta(
                    self._ultimo_vertice_poligonal, destino)
                origem_ant = self._ultimo_vertice_poligonal
                self._ultimo_vertice_poligonal = destino
                self._pos_mouse_poligonal = (x, y)
                self._origem_poligonal_recem_criada = False
                if criada:
                    self.mensagem_status.emit(
                        f"Aresta {{{origem_ant}, {destino}}} adicionada. Vértice atual: {destino} (Enter finaliza).", 0
                    )
                else:
                    self.mensagem_status.emit(
                        f"Aresta {{{origem_ant}, {destino}}} já existe. Vértice atual: {destino} (Enter finaliza).", 0
                    )
            self.update()
            return

        # MODO VÉRTICE
        if self._modo == "vertice":
            self.limpar_selecao()
            novo_vid = self.criar_vertice(x, y)
            self._vertices_selecionados.add(novo_vid)
            self._vertice_hover = novo_vid
            self.vertice_hover_alterado.emit(novo_vid)
            self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.setFocus()

        if event.button() != Qt.MouseButton.LeftButton:
            return

        pos_tela = event.position()
        pos_grafo = self._tela_para_grafo(pos_tela)
        x, y = pos_grafo.x(), pos_grafo.y()
        shift_pressionado = bool(
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        )

        vertice_clicado = self._obter_vertice_em(x, y)
        aresta_clicada = self._obter_aresta_em(x, y)

        # Clique no vazio: seleção por região (Shift no modo Seleção) ou pan
        if vertice_clicado is None and aresta_clicada is None:
            if self._modo == "selecao" and shift_pressionado:
                self._selecionando_area = True
                self._inicio_selecao = pos_tela.toPoint()
                self._rubber_band.setGeometry(
                    QRect(self._inicio_selecao, self._inicio_selecao)
                )
                self._rubber_band.show()
                event.accept()
                return

            self._fazendo_pan = True
            self._pan_moveu = False
            self._pan_inicio_pos = pos_tela
            self._pan_ultima_pos = pos_tela
            self._pan_pos_grafo = (x, y)
            event.accept()
            return

        # -----------------------------------------------------------------
        # MODO SELEÇÃO: multi-seleção (Shift) + arraste em grupo (SEM pan)
        # -----------------------------------------------------------------
        if self._modo == "selecao":
            shift_pressionado = bool(
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            )
            self._houve_arraste = False
            self._clique_inicial_x = x
            self._clique_inicial_y = y
            self._ultimo_x = x
            self._ultimo_y = y

            # 1. Prioridade para vértice
            if vertice_clicado is not None:
                if shift_pressionado:
                    if vertice_clicado in self._vertices_selecionados:
                        self._vertices_selecionados.remove(vertice_clicado)
                    else:
                        self._vertices_selecionados.add(vertice_clicado)
                # Só substitui a seleção se clicou fora do grupo já selecionado
                elif vertice_clicado not in self._vertices_selecionados:
                    self._vertices_selecionados = {vertice_clicado}
                    self._arestas_selecionadas.clear()

                self._arrastando_selecao = bool(
                    self._obter_vertices_para_mover())
                if self._arrastando_selecao:
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self._atualizar_status_selecao()
                self.update()
                return

            # 2. Aresta
            if aresta_clicada is not None:
                chave = self._normalizar_aresta(*aresta_clicada)
                if shift_pressionado:
                    if chave in self._arestas_selecionadas:
                        self._arestas_selecionadas.remove(chave)
                    else:
                        self._arestas_selecionadas.add(chave)
                else:
                    if chave not in self._arestas_selecionadas:
                        self._vertices_selecionados.clear()
                        self._arestas_selecionadas = {chave}

                self._arrastando_selecao = bool(
                    self._obter_vertices_para_mover())
                if self._arrastando_selecao:
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self._atualizar_status_selecao()
                self.update()
                return

            # 3. Clique no vazio
            if not shift_pressionado:
                self.limpar_selecao()
                if self._modo_anterior_selecao_tudo is not None:
                    modo_voltar = self._modo_anterior_selecao_tudo
                    self._modo_anterior_selecao_tudo = None
                    self.definir_modo(modo_voltar)
                else:
                    self._mostrar_mensagem_do_modo()
                    self.update()
            return

        # -----------------------------------------------------------------
        # MODO ARESTA (clique sobre vértice existente)
        # -----------------------------------------------------------------
        if self.modo_aresta:
            if vertice_clicado is None:
                return
            if self._origem_aresta is None:
                self._origem_aresta = vertice_clicado
                self._origem_aresta_recem_criada = False
                self.mensagem_status.emit(
                    f"Origem: vértice {self._origem_aresta}. Clique no vértice de destino (ou no vazio para criar um).", 0
                )
            else:
                if vertice_clicado == self._origem_aresta:
                    if self._origem_aresta_recem_criada:
                        self._remover_vertice_temporario(self._origem_aresta)
                    self._origem_aresta = None
                    self._origem_aresta_recem_criada = False
                    self._mostrar_mensagem_do_modo()
                else:
                    destino = vertice_clicado
                    criada = self.criar_aresta(self._origem_aresta, destino)
                    if criada:
                        self.mensagem_status.emit(
                            f"Aresta {{{self._origem_aresta}, {destino}}} criada.", 0)
                    else:
                        self.mensagem_status.emit(
                            f"Aresta {{{self._origem_aresta}, {destino}}} já existe.", 0)
                    self._origem_aresta = None
                    self._origem_aresta_recem_criada = False
                    self._vertice_hover = destino
                    self.vertice_hover_alterado.emit(destino)
            self.update()
            return

        # -----------------------------------------------------------------
        # MODO POLIGONAL (clique sobre vértice existente)
        # -----------------------------------------------------------------
        if self.modo_poligonal:
            if vertice_clicado is None:
                return
            if self._ultimo_vertice_poligonal is None:
                vid = vertice_clicado
                self._origem_poligonal_recem_criada = False
                self._ultimo_vertice_poligonal = vid
                self._pos_mouse_poligonal = (x, y)
                self.mensagem_status.emit(
                    f"Poligonal iniciada no vértice {vid}. Clique no próximo ponto ou pressione Enter para finalizar.", 0
                )
            else:
                self._pos_mouse_poligonal = (x, y)
                if vertice_clicado == self._ultimo_vertice_poligonal:
                    if self._origem_poligonal_recem_criada:
                        self._remover_vertice_temporario(
                            self._ultimo_vertice_poligonal)
                    self._ultimo_vertice_poligonal = None
                    self._pos_mouse_poligonal = None
                    self._origem_poligonal_recem_criada = False
                    self.mensagem_status.emit(
                        "Poligonal finalizada. Clique para iniciar outra.", 0
                    )
                else:
                    destino = vertice_clicado
                    criada = self.criar_aresta(
                        self._ultimo_vertice_poligonal, destino)
                    origem_ant = self._ultimo_vertice_poligonal
                    self._ultimo_vertice_poligonal = destino
                    self._pos_mouse_poligonal = (x, y)
                    self._origem_poligonal_recem_criada = False
                    if criada:
                        self.mensagem_status.emit(
                            f"Aresta {{{origem_ant}, {destino}}} adicionada. Vértice atual: {destino} (Enter finaliza).", 0
                        )
                    else:
                        self.mensagem_status.emit(
                            f"Aresta {{{origem_ant}, {destino}}} já existe. Vértice atual: {destino} (Enter finaliza).", 0
                        )
            self.update()
            return

        # -----------------------------------------------------------------
        # MODO SIMPLIFICAR
        # -----------------------------------------------------------------
        if self.modo_simplificar:
            if vertice_clicado is not None:
                vid = vertice_clicado
                if self.modelo.grafo.degree(vid) != 2:
                    return

                u, v = sorted(self.modelo.grafo.neighbors(vid))
                if not self.modelo.grafo.has_edge(u, v):
                    self.modelo.simplificar_vertice(vid)
                    self.grafo_alterado.emit()
                    self.mensagem_status.emit(
                        f"Vértice {vid} simplificado. Aresta {{{u}, {v}}} adicionada.", 5000)
                else:
                    self.mensagem_status.emit(
                        f"Simplificação não permitida pois aresta {{{u}, {v}}} já existe", 5000)

            self.update()
            return

        # -----------------------------------------------------------------
        # MODO DIVIDIR
        # -----------------------------------------------------------------
        if self.modo_dividir:
            if self._aresta_hover is not None:
                u, v = self._aresta_hover
                x1, y1 = self.modelo.posicoes[u]
                x2, y2 = self.modelo.posicoes[v]
                x3, y3 = (x1 + x2) / 2, (y1 + y2) / 2

                self.modelo.remover_aresta(u, v)
                vid = self.modelo.adicionar_vertice(x3, y3)
                self.modelo.adicionar_aresta(u, vid)
                self.modelo.adicionar_aresta(vid, v)

                self.grafo_alterado.emit()
                self.mensagem_status.emit(
                    f"Aresta {{{u}, {v}}} dividida pelo novo vértice {vid}.", 5000)

            self.update()
            return

        # -----------------------------------------------------------------
        # MODO VÉRTICE: selecionar / arrastar um único vértice ou aresta
        # -----------------------------------------------------------------
        if vertice_clicado is not None:
            self._vertice_ja_estava_selecionado = (
                self._vertices_selecionados == {vertice_clicado}
                and not self._arestas_selecionadas
            )
            self._houve_arraste = False
            self._clique_inicial_x = x
            self._clique_inicial_y = y
            self._ultimo_x = x
            self._ultimo_y = y

            # Seleção única: limpa qualquer seleção anterior e seleciona só este vértice
            self.limpar_selecao()
            self._vertices_selecionados.add(vertice_clicado)
            self._arrastando_vertice = vertice_clicado
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            return

        if aresta_clicada is not None:
            aresta_norm = self._normalizar_aresta(*aresta_clicada)
            self._aresta_ja_estava_selecionada = (
                self._arestas_selecionadas == {aresta_norm}
                and not self._vertices_selecionados
            )
            self._houve_arraste = False
            self._clique_inicial_x = x
            self._clique_inicial_y = y
            self._ultimo_x = x
            self._ultimo_y = y

            # Seleção única: limpa qualquer seleção anterior e seleciona só esta aresta
            self.limpar_selecao()
            self._arestas_selecionadas.add(aresta_norm)
            self._arrastando_aresta = aresta_norm
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            return

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos_tela = event.position()

        # 0. Atualiza retângulo da seleção por região
        if self._selecionando_area and self._inicio_selecao is not None:
            retangulo = QRect(
                self._inicio_selecao, pos_tela.toPoint()
            ).normalized()
            self._rubber_band.setGeometry(retangulo)
            event.accept()
            return

        # 0.1 Pan do canvas (ativo em qualquer modo exceto Seleção)
        if self._fazendo_pan:
            if (
                not self._pan_moveu
                and math.hypot(
                    pos_tela.x() - self._pan_inicio_pos.x(),
                    pos_tela.y() - self._pan_inicio_pos.y(),
                )
                > 3.0
            ):
                self._pan_moveu = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

            if self._pan_moveu:
                delta = pos_tela - self._pan_ultima_pos
                self._offset += delta
                self._pan_ultima_pos = pos_tela
                self.update()
            event.accept()
            return

        pos_grafo = self._tela_para_grafo(pos_tela)
        x, y = pos_grafo.x(), pos_grafo.y()

        # 1. Arraste em grupo no Modo Seleção
        if self._modo == "selecao" and self._arrastando_selecao:
            if not self._houve_arraste and math.hypot(x - self._clique_inicial_x, y - self._clique_inicial_y) > 3.0:
                self._houve_arraste = True

            if self._houve_arraste:
                dx = x - self._ultimo_x
                dy = y - self._ultimo_y
                self._ultimo_x = x
                self._ultimo_y = y

                for vid in self._obter_vertices_para_mover():
                    if vid in self.modelo.posicoes:
                        vx, vy = self.modelo.posicoes[vid]
                        self.modelo.atualizar_posicao(vid, vx + dx, vy + dy)
                self.update()
            else:
                self._ultimo_x = x
                self._ultimo_y = y
            return

        # 2. Arraste de vértice único no Modo Vértice
        if self._arrastando_vertice is not None:
            if not self._houve_arraste and math.hypot(x - self._clique_inicial_x, y - self._clique_inicial_y) > 3.0:
                self._houve_arraste = True

            if self._houve_arraste:
                dx = x - self._ultimo_x
                dy = y - self._ultimo_y
                self._ultimo_x = x
                self._ultimo_y = y

                vid = self._arrastando_vertice
                if vid in self.modelo.posicoes:
                    vx, vy = self.modelo.posicoes[vid]
                    self.modelo.atualizar_posicao(vid, vx + dx, vy + dy)
                self.update()
            else:
                self._ultimo_x = x
                self._ultimo_y = y
            return

        # 3. Arraste de aresta única no Modo Vértice
        if self._arrastando_aresta is not None:
            if not self._houve_arraste and math.hypot(x - self._clique_inicial_x, y - self._clique_inicial_y) > 3.0:
                self._houve_arraste = True

            if self._houve_arraste:
                dx = x - self._ultimo_x
                dy = y - self._ultimo_y
                self._ultimo_x = x
                self._ultimo_y = y

                u, v = self._arrastando_aresta
                for vid in (u, v):
                    if vid in self.modelo.posicoes:
                        vx, vy = self.modelo.posicoes[vid]
                        self.modelo.atualizar_posicao(vid, vx + dx, vy + dy)
                self.update()
            else:
                self._ultimo_x = x
                self._ultimo_y = y
            return

        # 4. Atualiza estado de hover (repinta apenas se o alvo sob o mouse mudar)
        novo_v_hover = self._obter_vertice_em(x, y)
        nova_a_hover = None if novo_v_hover is not None else self._obter_aresta_em(
            x, y)

        if novo_v_hover != self._vertice_hover or nova_a_hover != self._aresta_hover:
            v_anterior = self._vertice_hover
            self._vertice_hover = novo_v_hover
            self._aresta_hover = nova_a_hover
            if novo_v_hover != v_anterior:
                self.vertice_hover_alterado.emit(novo_v_hover)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if (
            self._selecionando_area
            and event.button() == Qt.MouseButton.LeftButton
            and self._inicio_selecao is not None
        ):
            retangulo_tela = QRect(
                self._inicio_selecao, event.position().toPoint()).normalized()
            self._rubber_band.hide()
            self._selecionando_area = False
            self._inicio_selecao = None

            self._selecionar_na_regiao(retangulo_tela)
            event.accept()
            return

        super().mouseReleaseEvent(event)

        if self._fazendo_pan:
            moveu = self._pan_moveu
            px, py = self._pan_pos_grafo
            self._fazendo_pan = False
            self._pan_moveu = False
            self._restaurar_cursor_modo()

            if not moveu:
                self._tratar_clique_vazio(px, py)

            event.accept()
            return

        if self._arrastando_selecao:
            self._arrastando_selecao = False
            self._houve_arraste = False
            self._restaurar_cursor_modo()
            return

        if self._arrastando_vertice is not None:
            # Se clicou em um vértice que já estava selecionado e não arrastou, tira a seleção
            if self._vertice_ja_estava_selecionado and not self._houve_arraste:
                self.limpar_selecao()
                self.update()

            self._arrastando_vertice = None
            self._vertice_ja_estava_selecionado = False
            self._houve_arraste = False
            self._restaurar_cursor_modo()
            return

        if self._arrastando_aresta is not None:
            if self._aresta_ja_estava_selecionada and not self._houve_arraste:
                self.limpar_selecao()
                self.update()

            self._arrastando_aresta = None
            self._aresta_ja_estava_selecionada = False
            self._houve_arraste = False
            self._restaurar_cursor_modo()
            return

    def leaveEvent(self, event) -> None:
        """Limpa o destaque de hover quando o cursor sai da área do canvas."""
        if self._vertice_hover is not None or self._aresta_hover is not None:
            v_anterior = self._vertice_hover
            self._vertice_hover = None
            self._aresta_hover = None
            if v_anterior is not None:
                self.vertice_hover_alterado.emit(None)
            self.update()
        super().leaveEvent(event)

    def _selecionar_na_regiao(self, retangulo_tela: QRect) -> None:
        """Seleciona vértices (e arestas entre eles) dentro da região arrastada."""
        if retangulo_tela.width() < 3 and retangulo_tela.height() < 3:
            return

        canto1 = self._tela_para_grafo(QPointF(retangulo_tela.topLeft()))
        canto2 = self._tela_para_grafo(QPointF(retangulo_tela.bottomRight()))
        regiao_grafo = QRectF(canto1, canto2).normalized()

        for vid, (vx, vy) in self.modelo.posicoes.items():
            if regiao_grafo.contains(QPointF(vx, vy)):
                self._vertices_selecionados.add(vid)

        for u, v in self.modelo.grafo.edges():
            if u in self._vertices_selecionados and v in self._vertices_selecionados:
                self._arestas_selecionadas.add(self._normalizar_aresta(u, v))

        self._atualizar_status_selecao()
        self.update()

    def _atualizar_status_selecao(self) -> None:
        qtd_v = len(self._vertices_selecionados)
        qtd_a = len(self._arestas_selecionadas)
        if qtd_v == 0 and qtd_a == 0:
            self._mostrar_mensagem_do_modo()
        else:
            texto, _ = Mensagem.SELECAO_MULTIPLA.formatar(
                qtd_v=qtd_v, qtd_a=qtd_a)
            self.mensagem_status.emit(texto, 0)

    def _mensagem_do_modo(self) -> Mensagem:
        mapa = {
            "selecao": Mensagem.MODO_SELECAO,
            "vertice": Mensagem.MODO_VERTICE,
            "aresta": Mensagem.MODO_ARESTA,
            "poligonal": Mensagem.MODO_POLIGONAL,
            "simplificar": Mensagem.MODO_SIMPLIFICAR,
            "dividir": Mensagem.MODO_DIVIDIR
        }
        return mapa[self._modo]

    def _remover_vertice_temporario(self, vid: int) -> None:
        """Remove um vértice recém-criado ao cancelar uma operação em andamento."""
        if vid not in self.modelo.grafo:
            return
        self.modelo.remover_vertice(vid)
        if vid == self.modelo._proximo_id - 1:
            self.modelo._proximo_id -= 1
        if self._vertice_hover == vid:
            self._vertice_hover = None
            self.vertice_hover_alterado.emit(None)
        self.limpar_selecao()
        self.grafo_alterado.emit()

    def _mostrar_mensagem_do_modo(self) -> None:
        """Reexibe na barra de status a mensagem padrão do modo atual."""
        definir_mensagem_principal(self._mensagem_do_modo())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.modo_poligonal and self._ultimo_vertice_poligonal is not None:
                if self._origem_poligonal_recem_criada:
                    self._remover_vertice_temporario(
                        self._ultimo_vertice_poligonal)
                self._ultimo_vertice_poligonal = None
                self._pos_mouse_poligonal = None
                self._origem_poligonal_recem_criada = False
                self.mensagem_status.emit(
                    "Poligonal finalizada. Clique para iniciar outra poligonal.", 0
                )
                self.update()
                return

        if event.key() == Qt.Key.Key_Escape:
            if self._origem_aresta is not None:
                if self._origem_aresta_recem_criada:
                    vid_removido = self._origem_aresta
                    self.modelo.remover_vertice(vid_removido)
                    if vid_removido == self.modelo._proximo_id - 1:
                        self.modelo._proximo_id -= 1
                    if self._vertice_hover == vid_removido:
                        self._vertice_hover = None
                        self.vertice_hover_alterado.emit(None)
                    self.grafo_alterado.emit()

                self._origem_aresta = None
                self._origem_aresta_recem_criada = False
                self._mostrar_mensagem_do_modo()
            elif self._ultimo_vertice_poligonal is not None:
                if self._origem_poligonal_recem_criada:
                    self._remover_vertice_temporario(
                        self._ultimo_vertice_poligonal)
                self._ultimo_vertice_poligonal = None
                self._pos_mouse_poligonal = None
                self._origem_poligonal_recem_criada = False
                self._mostrar_mensagem_do_modo()
            elif self._modo_anterior_selecao_tudo is not None:
                modo_voltar = self._modo_anterior_selecao_tudo
                self._modo_anterior_selecao_tudo = None
                self.limpar_selecao()
                self.definir_modo(modo_voltar)
            elif self._modo == "selecao" and (self._vertices_selecionados or self._arestas_selecionadas):
                self.limpar_selecao()
                self._mostrar_mensagem_do_modo()
            elif self._modo != "vertice":
                self.definir_modo("vertice")
            else:
                self.limpar_selecao()
                self._mostrar_mensagem_do_modo()
            self.update()
        else:
            super().keyPressEvent(event)

    def animar_para_layout(
        self,
        novo_grafo,
        duracao_ms: int = 500,
        registrar_undo: bool = True,
    ) -> None:
        """
        Anima suavemente a transição das posições dos vértices (e consequentemente
        das arestas) do grafo atual para as posições de um novo grafo isomorfo.

        Args:
            novo_grafo: Instância do modelo com as novas coordenadas dos vértices (ou dict {id_vertice: (x, y)}).
            duracao_ms: Duração total da animação em milissegundos.
            registrar_undo: Se True, registra a alteração na pilha de Undo ao finalizar.
        """

        # 1. Interrompe qualquer animação de layout anterior ainda em andamento
        if getattr(self, "_animacao_layout", None) is not None:
            self._animacao_layout.stop()

        estado_antes = self.modelo.capturar_estado() if registrar_undo else None

        # 2. Extrai o mapa de posições destino {vid: (x_final, y_final)}
        posicoes_finais: dict[int, tuple[float, float]] = {}
        if isinstance(novo_grafo, dict):
            posicoes_finais = dict(novo_grafo)
        elif hasattr(novo_grafo, "vertices"):
            for vid, dados in novo_grafo.vertices.items():
                if isinstance(dados, (tuple, list)):
                    posicoes_finais[vid] = (
                        float(dados[0]), float(dados[1]))
                elif hasattr(dados, "x") and hasattr(dados, "y"):
                    posicoes_finais[vid] = (float(dados.x), float(dados.y))

        # 3. Captura as posições iniciais apenas dos vértices presentes em ambos
        posicoes_iniciais: dict[int, tuple[float, float]] = {}
        for vid in self.modelo.posicoes:
            if vid in posicoes_finais:
                dados_atuais = self.modelo.posicoes[vid]
                if isinstance(dados_atuais, (tuple, list)):
                    posicoes_iniciais[vid] = (
                        float(dados_atuais[0]), float(dados_atuais[1]))
                elif hasattr(dados_atuais, "x") and hasattr(dados_atuais, "y"):
                    posicoes_iniciais[vid] = (
                        float(dados_atuais.x), float(dados_atuais.y))

        if not posicoes_iniciais:
            return

        # 4. Configura a animação interpolando t de 0.0 a 1.0
        animacao = QVariantAnimation(self)
        animacao.setDuration(duracao_ms)
        animacao.setStartValue(0.0)
        animacao.setEndValue(1.0)
        animacao.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def _atualizar_quadro(progresso: float) -> None:
            for vid, (x0, y0) in posicoes_iniciais.items():
                x1, y1 = posicoes_finais[vid]
                nx = x0 + (x1 - x0) * progresso
                ny = y0 + (y1 - y0) * progresso
                self._definir_posicao_vertice(vid, nx, ny)

            self.update()

        def _ao_finalizar() -> None:
            # Garante precisão exata nas coordenadas finais e atualiza tabelas/estado
            for vid, (x1, y1) in posicoes_finais.items():
                if vid in posicoes_iniciais:
                    self._definir_posicao_vertice(vid, x1, y1)

            self._animacao_layout = None
            if (
                registrar_undo
                and estado_antes is not None
                and estado_antes["posicoes"] != self.modelo.posicoes
            ):
                self.alteracao_concluida.emit(estado_antes, "Aplicar layout")

            self.grafo_alterado.emit()
            self.update()

        animacao.valueChanged.connect(_atualizar_quadro)
        animacao.finished.connect(_ao_finalizar)

        self._animacao_layout = animacao
        animacao.start()

    def _definir_posicao_vertice(self, vid: int, x: float, y: float) -> None:
        """Atualiza a coordenada (x, y) de um vértice no modelo atual."""
        if hasattr(self.modelo, "mover_vertice"):
            self.modelo.mover_vertice(vid, x, y)
            return

        vertice = self.modelo.posicoes[vid]
        if isinstance(vertice, tuple):
            self.modelo.posicoes[vid] = (x, y)
        elif hasattr(vertice, "x") and hasattr(vertice, "y"):
            vertice.x = x
            vertice.y = y

    def _cor_do_modo_atual(self) -> QColor:
        mapa_cores = {
            "selecao": self._cor_selecao,
            "vertice": self._cor_vertice,
            "aresta": self._cor_aresta,
            "poligonal": self._cor_poligonal,
            "simplificar": self._cor_simplificar,
            "dividir": self._cor_dividir,
        }
        return mapa_cores.get(self._modo, self._cor_vertice)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.update()

    def alternar_grade(self, visivel: bool) -> None:
        """Exibe ou oculta a grade quadriculada de fundo no canvas."""
        self._mostrar_grade = visivel
        self.update()

    def _normalizar_aresta(self, u: int, v: int) -> tuple[int, int]:
        return (u, v) if u < v else (v, u)

    @contextmanager
    def _com_undo(self, descricao: str):
        estado_antes = self.modelo.capturar_estado()
        try:
            yield
        finally:
            estado_depois = self.modelo.capturar_estado()
            if (
                estado_antes["posicoes"] != estado_depois["posicoes"]
                or set(estado_antes["grafo"].nodes) != set(estado_depois["grafo"].nodes)
                or set(estado_antes["grafo"].edges) != set(estado_depois["grafo"].edges)
            ):
                self.alteracao_concluida.emit(estado_antes, descricao)
