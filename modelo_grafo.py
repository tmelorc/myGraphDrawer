# bug: se é euleriano, ao adicionar mais arestas, não atualiza o ciclo; destaque continua antigo
# Novo arquivo: SP_FileIcon

# Abrir pasta/arquivo: SP_DialogOpenButton ou SP_DirOpenIcon

# Desfazer / Voltar: SP_ArrowBack

# Refazer / Avançar: SP_ArrowForward

# Lixeira / Limpar: SP_TrashIcon

import json
from typing import Any, Callable, Dict, List, Optional, Tuple
import networkx as nx
import numpy as np
import re

from hamiltoniano import analisar_hamiltoniano, formatar_status, resultado_vazio

# Registro global de métricas para facilitar extensões futuras
_METRICAS_REGISTRADAS: List[Tuple[str, Callable[["ModeloGrafo"], Any]]] = []


def registrar_metrica(nome_exibicao: str):
    """
    Decorador que registra automaticamente uma propriedade ou algoritmo
    para ser exibido no painel de análise da interface.
    """
    def decorator(func: Callable[["ModeloGrafo"], Any]):
        _METRICAS_REGISTRADAS.append((nome_exibicao, func))
        return func
    return decorator


class ModeloGrafo:
    """
    Gerencia a representação matemática do grafo simples não-direcionado (NetworkX),
    controle de IDs incrementais, matrizes e persistência em JSON.
    """

    def __init__(self) -> None:
        self.grafo: nx.Graph = nx.Graph()
        self.sub_grafo_nao_planar = None
        self._proximo_id: int = 0
        # Armazena coordenadas visuais {id_vertice: (x, y)} para sincronia e JSON
        self.posicoes: Dict[int, Tuple[float, float]] = {}
        self.kuratowski = ""

        # Estado da análise hamiltoniana
        self.resultado_hamiltoniano: Dict[str, Any] = resultado_vazio()
        self.has_hamiltonian_cycle: Optional[bool] = False
        self.has_hamiltonian_path: Optional[bool] = False
        self.hamiltonian_cycle: List[Tuple[int, int]] = []
        self.hamiltonian_path: List[Tuple[int, int]] = []
        self.eulerian_cycle: List[Tuple[int, int]] = []
        self.eulerian_path: List[Tuple[int, int]] = []
    # =========================================================================
    # 1. MANIPULAÇÃO DE VÉRTICES E ARESTAS (REGRAS DE GRAFO SIMPLES)
    # =========================================================================

    def limpar(self) -> None:
        """Reseta completamente o grafo e o contador de IDs."""
        self.grafo.clear()
        self.posicoes.clear()
        self._proximo_id = 0

    def adicionar_vertice(self, x: float, y: float, vertice_id: Optional[int] = None) -> int:
        """
        Adiciona um vértice ao grafo com ID incremental fixo.
        Se vertice_id for informado (ex: ao carregar JSON), utiliza-o e ajusta o contador.
        """
        if vertice_id is None:
            vid = self._proximo_id
            self._proximo_id += 1
        else:
            vid = int(vertice_id)
            if vid >= self._proximo_id:
                self._proximo_id = vid + 1

        self.grafo.add_node(vid)
        self.posicoes[vid] = (float(x), float(y))
        return vid

    def atualizar_posicao(self, vid: int, x: float, y: float) -> None:
        """Atualiza as coordenadas visuais armazenadas de um vértice."""
        if vid in self.posicoes:
            self.posicoes[vid] = (float(x), float(y))

    def remover_vertice(self, vid: int) -> bool:
        """Remove o vértice e suas arestas incidentes sem renumerar os demais."""
        if vid in self.grafo:
            self.grafo.remove_node(vid)
            self.posicoes.pop(vid, None)
            return True
        return False

    def remover_vertices_isolados(self) -> List[int]:
        """Remove todos os vértices de grau 0 e retorna a lista de IDs removidos."""
        isolados = list(nx.isolates(self.grafo))
        for vid in isolados:
            self.remover_vertice(vid)

        # Se todos os vértices eram isolados, reseta o contador de IDs
        if isolados and self.grafo.number_of_nodes() == 0:
            self.limpar()

        return isolados

    def adicionar_aresta(self, u: int, v: int) -> bool:
        """
        Adiciona uma aresta não-direcionada {u, v}.
        Bloqueia laços (u == v) e arestas múltiplas (já existentes).
        Retorna True se a aresta foi criada, False caso contrário.
        """
        if u == v:
            return False  # Bloqueia laço (self-loop)
        if u not in self.grafo or v not in self.grafo:
            return False
        if self.grafo.has_edge(u, v):
            return False  # Bloqueia aresta paralela

        self.grafo.add_edge(u, v)
        return True

    def remover_aresta(self, u: int, v: int) -> bool:
        """Remove a aresta entre u e v, se existir."""
        if self.grafo.has_edge(u, v):
            self.grafo.remove_edge(u, v)
            return True
        return False

    def simplificar_vertice(self, vid: int) -> bool:
        """Simplifica o caminho se o vértice tem grau 2 e não está em um ciclo."""
        if vid in self.grafo:
            grau = self.grafo.degree(vid)
            if grau == 2:
                vizinhos = sorted(self.grafo.neighbors(vid))
                u, v = vizinhos[0], vizinhos[1]

                if not self.grafo.has_edge(u, v):
                    self.remover_vertice(vid)
                    self.adicionar_aresta(u, v)
                    return True
        return False

    def vertices_ordenados(self) -> List[int]:
        """Retorna a lista de IDs dos vértices ativos em ordem crescente."""
        return sorted(self.grafo.nodes())

    # =========================================================================
    # 2. MATRIZES DO GRAFO (ADJACÊNCIA, INCIDÊNCIA E LAPLACIANA)
    # =========================================================================

    def obter_vertices_de_corte(self) -> set[int]:
        """Retorna o conjunto de IDs dos vértices de corte (pontos de articulação)."""
        if self.grafo.number_of_nodes() < 3:
            return set()

        grafo_base = self.grafo.to_undirected() if self.grafo.is_directed() else self.grafo
        return set(nx.articulation_points(grafo_base))

    def obter_matriz_adjacencia(self) -> Tuple[List[int], np.ndarray]:
        """Retorna (lista_ids_ordenados, matriz_adjacencia_numpy)."""
        nos = self.vertices_ordenados()
        if not nos:
            return [], np.zeros((0, 0), dtype=int)
        mat = nx.to_numpy_array(self.grafo, nodelist=nos, dtype=int)
        return nos, mat

    def obter_matriz_incidencia(self) -> Tuple[List[int], List[Tuple[int, int]], np.ndarray]:
        """
        Retorna (lista_ids_ordenados, lista_arestas_ordenadas, matriz_incidencia_numpy).
        Cada linha corresponde a um vértice e cada coluna a uma aresta.
        """
        nos = self.vertices_ordenados()
        arestas = sorted(tuple(sorted(e)) for e in self.grafo.edges())
        if not nos or not arestas:
            return nos, arestas, np.zeros((len(nos), len(arestas)), dtype=int)

        # incidence_matrix retorna matriz esparsa com floats; convertemos para int denso
        mat_esparsa = nx.incidence_matrix(
            self.grafo, nodelist=nos, edgelist=arestas, oriented=False)
        mat = mat_esparsa.toarray().astype(int)
        return nos, arestas, mat

    def obter_matriz_laplaciana(self) -> Tuple[List[int], np.ndarray]:
        """Retorna (lista_ids_ordenados, matriz_laplaciana_L = D - A)."""
        nos = self.vertices_ordenados()
        if not nos:
            return [], np.zeros((0, 0), dtype=int)
        mat_esparsa = nx.laplacian_matrix(self.grafo, nodelist=nos)
        mat = mat_esparsa.toarray().astype(int)
        return nos, mat

    def salvar_matriz_adjacencia_csv(self, caminho_arquivo: str, separador: str = " ") -> None:
        """Grava a matriz de adjacência em texto, uma linha por vértice, valores separados por `separador`."""
        _, matriz = self.obter_matriz_adjacencia()
        with open(caminho_arquivo, "w", encoding="utf-8", newline="\n") as f:
            for linha in matriz:
                f.write(separador.join(str(int(v)) for v in linha) + "\n")

    # =========================================================================
    # 3. ALGORITMOS VISUAIS AUXILIARES
    # =========================================================================

    def obter_particoes_bipartido(self) -> Optional[Tuple[List[int], List[int]]]:
        """
        Retorna (particao_0, particao_1) com os IDs ordenados de cada partição
        se o grafo for bipartido, ou None caso contrário.
        """
        if self.grafo.number_of_nodes() == 0:
            return [], []

        try:
            cores = nx.bipartite.color(self.grafo)
        except nx.NetworkXError:
            return None

        particao_a = sorted(vid for vid, c in cores.items() if c == 0)
        particao_b = sorted(vid for vid, c in cores.items() if c == 1)
        return particao_a, particao_b

    def calcular_caminho_minimo(self, origem: int, destino: int) -> Optional[List[int]]:
        """Retorna a sequência de vértices do menor caminho entre origem e destino, ou None."""
        if origem not in self.grafo or destino not in self.grafo:
            return None
        try:
            return nx.shortest_path(self.grafo, source=origem, target=destino)
        except nx.NetworkXNoPath:
            return None

    def obter_componentes_conexas(self) -> List[List[int]]:
        """Retorna lista de listas com os IDs de cada componente conexo."""
        return [sorted(list(comp)) for comp in nx.connected_components(self.grafo)]

    def obter_pontes(self) -> List[Tuple[int, int]]:
        """Arestas cuja remoção aumenta o número de componentes conexos, como (u, v) com u < v."""
        return sorted((min(u, v), max(u, v)) for u, v in nx.bridges(self.grafo))

    def obter_arvore_geradora(self) -> Optional[List[Tuple[int, int]]]:
        """Retorna uma lista de arestas (u, v) que formam uma árvore geradora, ou None se o grafo for desconexo."""
        # if not nx.is_connected(self.grafo):
        #     return None
        arvore = nx.minimum_spanning_tree(self.grafo)
        return sorted((min(u, v), max(u, v)) for u, v in arvore.edges())

    def atualizar_hamiltoniano(self) -> Dict[str, Any]:
        """Executa a análise hamiltoniana uma vez e atualiza o cache do modelo."""
        res = analisar_hamiltoniano(self.grafo)
        self.resultado_hamiltoniano = res
        self.has_hamiltonian_cycle = res["tem_ciclo"]
        self.has_hamiltonian_path = res["tem_caminho"]
        self.hamiltonian_cycle = res["ciclo_arestas"]
        self.hamiltonian_path = res["caminho_arestas"]
        return res

    # =========================================================================
    # 4. MÉTRICAS EXTENSÍVEIS (PAINEL LATERAL)
    # =========================================================================

    def calcular_todas_metricas(self) -> List[Tuple[str, str]]:
        """Executa todas as métricas registradas e retorna pares (Nome, Valor Formatado)."""

        self.atualizar_hamiltoniano()

        resultados: List[Tuple[str, str]] = []
        for nome, func in _METRICAS_REGISTRADAS:
            try:
                valor = func(self)
                resultados.append((nome, str(valor)))
            except Exception as exc:
                resultados.append((nome, f"Erro: {exc}"))
        return resultados

    @registrar_metrica("Ordem |V| (Vértices)")
    def metrica_ordem(self) -> int:
        return self.grafo.number_of_nodes()

    @registrar_metrica("Tamanho |E| (Arestas)")
    def metrica_tamanho(self) -> int:
        return self.grafo.number_of_edges()

    @registrar_metrica("Grau Mínimo (δ)")
    def metrica_grau_min(self) -> str:
        if self.grafo.number_of_nodes() == 0:
            return "-"
        return str(min(d for _, d in self.grafo.degree()))

    @registrar_metrica("Grau Máximo (Δ)")
    def metrica_grau_max(self) -> str:
        if self.grafo.number_of_nodes() == 0:
            return "-"
        return str(max(d for _, d in self.grafo.degree()))

    @registrar_metrica("Grau Médio")
    def metrica_grau_medio(self) -> str:
        n = self.grafo.number_of_nodes()
        if n == 0:
            return "-"
        media = (2 * self.grafo.number_of_edges()) / n
        return f"{media:.2f}"

    @registrar_metrica("Conexo")
    def metrica_conexo(self) -> str:
        if self.grafo.number_of_nodes() == 0:
            return "-"
        return "Sim" if nx.is_connected(self.grafo) else "Não"

    @registrar_metrica("Componentes Conexas")
    def metrica_num_componentes(self) -> int:
        if self.grafo.number_of_nodes() == 0:
            return 0
        return nx.number_connected_components(self.grafo)

    @registrar_metrica("Pontes")
    def metrica_pontes(self) -> int:
        return len(self.obter_pontes())

    @registrar_metrica("Planar")
    def metrica_planar(self) -> str:
        self.sub_grafo_nao_planar = None

        if self.grafo.number_of_nodes() == 0:
            return "-"

        if self.grafo.number_of_nodes() < 5:
            return "Sim"
        eh_planar, sub_grafo = nx.check_planarity(
            self.grafo, counterexample=True)
        if not eh_planar:
            self.sub_grafo_nao_planar = list(sub_grafo.edges())

            # print(sub_grafo.edges())
            graus = [d for v, d in sub_grafo.degree()]
            if 4 in graus:
                self.kuratowski = 'K_5'
            if 4 not in graus:
                self.kuratowski = 'K_{3,3}'

        return "Sim" if eh_planar else "Não"

    @registrar_metrica("Euleriano (somente caminho)")
    def metrica_semieuleriano(self) -> str:
        """G is semi-Eulerian if it has an Eulerian path but no Eulerian circuit."""
        if self.grafo.number_of_nodes() < 2:
            return "-"

        if nx.is_semieulerian(self.grafo):
            self.eulerian_path = list(nx.eulerian_path(self.grafo))
            return "Sim"

        self.eulerian_path = []
        return "Não"

    @registrar_metrica("Euleriano (ciclo)")
    def metrica_euleriano(self) -> str:
        """A graph is Eulerian if it has an Eulerian circuit. An Eulerian circuit is a closed walk that includes each edge of a graph exactly once."""
        if self.grafo.number_of_nodes() < 2:
            return "-"

        if nx.is_eulerian(self.grafo):
            self.eulerian_cycle = list(nx.eulerian_circuit(self.grafo))
            return "Sim"

        self.eulerian_cycle = []
        return "Não"

    @registrar_metrica("Hamiltoniano (caminho)")
    def metrica_hamiltoniano(self) -> str:
        return formatar_status(self.has_hamiltonian_path)

    @registrar_metrica("Hamiltoniano (ciclo)")
    def metrica_ciclo_hamiltoniano(self) -> str:
        return formatar_status(self.has_hamiltonian_cycle)

    @registrar_metrica("Árvore")
    def metrica_arvore(self) -> str:
        if self.grafo.number_of_nodes() == 0:
            return "-"
        return "Sim" if nx.is_tree(self.grafo) else "Não"

    @registrar_metrica("Bipartido")
    def metrica_bipartido(self) -> str:
        if self.grafo.number_of_nodes() == 0:
            return "-"
        return "Sim" if nx.is_bipartite(self.grafo) else "Não"

    # =========================================================================
    # 5. PERSISTÊNCIA EM JSON (SALVAR E ABRIR)
    # =========================================================================
    # todo: mover isso para janela principal

    def salvar_json(self, caminho_arquivo: str) -> None:
        """Exporta a topologia e as posições visuais dos vértices para JSON."""
        dados = {
            "aplicacao": "myGraphDrawer",
            "tipo": "nao_direcionado",
            "proximo_id": self._proximo_id,
            "vertices": [
                {
                    "id": vid,
                    "x": self.posicoes[vid][0],
                    "y": self.posicoes[vid][1],
                }
                for vid in self.vertices_ordenados()
            ],
            "arestas": [
                {"origem": int(u), "destino": int(v)}
                for u, v in sorted(tuple(sorted(e)) for e in self.grafo.edges())
            ],
        }
        with open(caminho_arquivo, "w", encoding="utf-8") as f:
            json.dump(dados, f, indent=2, ensure_ascii=False)

    def carregar_json(self, caminho_arquivo: str) -> None:
        """Lê um arquivo JSON e reconstrói o grafo e suas coordenadas."""
        with open(caminho_arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)

        self.limpar()

        for v in dados.get("vertices", []):
            self.adicionar_vertice(
                x=float(v["x"]),
                y=float(v["y"]),
                vertice_id=int(v["id"]),
            )

        for a in dados.get("arestas", []):
            self.adicionar_aresta(int(a["origem"]), int(a["destino"]))

        # Garante que o contador respeite o maior ID salvo ou o valor explícito
        if "proximo_id" in dados:
            self._proximo_id = max(self._proximo_id, int(dados["proximo_id"]))

    def substituir_grafo(self, grafo: nx.Graph,
                         posicoes: Dict[int, Tuple[float, float]]) -> None:
        """Substitui todo o conteúdo do modelo (vértices 0..n-1 esperados)."""
        self.grafo = grafo
        self.posicoes = {int(v): (float(x), float(y))
                         for v, (x, y) in posicoes.items()}
        self._proximo_id = max(grafo.nodes) + \
            1 if grafo.number_of_nodes() else 0

    # =========================================================================
    # 6. Encontrar caminho Hamiltoniano (Backtracking com heurística de Warnsdorff)
    # =========================================================================

    def encontrar_caminho_mais_longo(grafo: nx.Graph, limite_vertices: int = 30) -> List[int]:
        """
        Encontra um caminho simples de comprimento máximo (em número de arestas)
        em um grafo simples não direcionado.
        """
        if grafo.number_of_nodes() == 0 or grafo.number_of_edges() == 0:
            return []

        if grafo.number_of_nodes() > limite_vertices:
            raise ValueError(
                f"O cálculo exato do caminho mais longo é limitado a {limite_vertices} vértices."
            )

        melhor_caminho: List[int] = []

        # Ordena os vértices iniciais pelos de menor grau (bons extremos de caminhos)
        vertices_ordenados = sorted(
            grafo.nodes(), key=lambda v: grafo.degree(v))

        for inicio in vertices_ordenados:
            componente = nx.node_connected_component(grafo, inicio)
            max_possivel_comp = len(componente)

            # Se já encontramos um caminho que visita toda esta componente, pula
            if len(melhor_caminho) >= max_possivel_comp:
                continue

            visitados = {inicio}
            caminho_atual = [inicio]

            def dfs(atual: int) -> None:
                nonlocal melhor_caminho

                if len(caminho_atual) > len(melhor_caminho):
                    melhor_caminho = list(caminho_atual)

                # Poda: mesmo visitando todos os vértices restantes da componente, não supera o melhor
                restantes = max_possivel_comp - len(visitados)
                if len(caminho_atual) + restantes <= len(melhor_caminho):
                    return

                # Explora vizinhos com menos saídas livres primeiro (heurística de Warnsdorff)
                vizinhos = [
                    v for v in grafo.neighbors(atual) if v not in visitados
                ]
                vizinhos.sort(key=lambda v: sum(
                    1 for u in grafo.neighbors(v) if u not in visitados))

                for vizinho in vizinhos:
                    visitados.add(vizinho)
                    caminho_atual.append(vizinho)
                    dfs(vizinho)
                    caminho_atual.pop()
                    visitados.remove(vizinho)

                    # Se já atingiu o teto teórico do grafo inteiro, encerra cedo
                    if len(melhor_caminho) == grafo.number_of_nodes():
                        return

            dfs(inicio)
            if len(melhor_caminho) == grafo.number_of_nodes():
                break

        return melhor_caminho

    def carregar_de_matriz_adjacencia(self, matriz: np.ndarray) -> Tuple[nx.Graph, dict]:
        """
        Constrói um grafo simples não-direcionado a partir de uma matriz quadrada.
        Se a matriz não for simétrica, considera a união (A | A.T) > 0.
        """
        n = matriz.shape[0]
        # Ignora diagonal principal (laços) e simetriza para grafo simples não-direcionado
        adj_simples = ((matriz + matriz.T) > 0).astype(int)
        np.fill_diagonal(adj_simples, 0)

        g = nx.from_numpy_array(adj_simples)
        if n == 1:
            pos = {0: (0.0, 0.0)}
        elif nx.is_connected(g):
            pos = nx.kamada_kawai_layout(g)
        else:
            pos = nx.spring_layout(g, seed=42)
        return g, pos

    def definir_aresta(self, u: int, v: int, existe: bool) -> bool:
        """
        Define a existência da aresta (u, v) em um grafo simples não-direcionado.
        Retorna True se houve alteração real no grafo.
        """
        if u == v or u not in self.grafo or v not in self.grafo:
            return False

        ja_existe = self.grafo.has_edge(u, v)
        if existe and not ja_existe:
            self.adicionar_aresta(u, v)
            return True
        if not existe and ja_existe:
            self.remover_aresta(u, v)
            return True
        return False

    def capturar_estado(self) -> dict:
        """Retorna uma cópia leve do estado atual do grafo para Undo/Redo."""
        return {
            "grafo": self.grafo.copy(),
            "posicoes": dict(self.posicoes),
            "proximo_id": self._proximo_id,
        }

    def restaurar_estado(self, estado: dict) -> None:
        """Restaura o grafo a partir de um snapshot gerado por capturar_estado()."""
        self.grafo = estado["grafo"].copy()
        self.posicoes = dict(estado["posicoes"])
        self._proximo_id = estado["proximo_id"]
        # Limpa caches de algoritmos para evitar dados desatualizados
        self.resultado_hamiltoniano: Dict[str, Any] = resultado_vazio()
        self.has_hamiltonian_cycle: Optional[bool] = False
        self.has_hamiltonian_path: Optional[bool] = False
        self.hamiltonian_cycle: List[Tuple[int, int]] = []
        self.hamiltonian_path: List[Tuple[int, int]] = []
        self.eulerian_cycle: List[Tuple[int, int]] = []
        self.eulerian_path: List[Tuple[int, int]] = []


def parsear_texto_matriz(texto: str) -> np.ndarray:
    """
    Converte texto livre (CSV, espaços, colchetes Python ou linhas binárias compactas)
    em uma matriz quadrada NumPy de inteiros.
    Lança ValueError com mensagem clara se o formato for inválido.
    """
    linhas_brutas = [linha.strip()
                     for linha in texto.strip().splitlines() if linha.strip()]
    if not linhas_brutas:
        raise ValueError("A entrada está vazia.")

    matriz = []
    for idx, linha in enumerate(linhas_brutas):
        # Remove colchetes de listas Python/NumPy e vírgulas nas pontas
        limpa = linha.strip("[](),; \t")
        if not limpa:
            continue

        # Caso compacto sem separadores (ex: "0110")
        if re.fullmatch(r"[01]+", limpa) and len(limpa) > 1:
            valores = [int(ch) for ch in limpa]
        else:
            partes = [p for p in re.split(r"[\s,;]+", limpa) if p]
            try:
                valores = [int(float(p)) for p in partes]
            except ValueError as exc:
                raise ValueError(
                    f"Valor não numérico na linha {idx + 1}: '{linha}'") from exc

        matriz.append(valores)

    n = len(matriz)
    if any(len(linha) != n for linha in matriz):
        raise ValueError(
            f"A matriz precisa ser quadrada.")

    arr = np.array(matriz, dtype=int)
    if np.any(arr < 0):
        raise ValueError(
            "A matriz de adjacência não pode conter valores negativos.")

    return arr
