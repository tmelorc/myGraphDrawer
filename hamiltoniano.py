from typing import Dict, List, Optional, Tuple
import networkx as nx


def resultado_vazio() -> Dict:
    return {
        "tem_ciclo": None,
        "ciclo_vertices": [],
        "ciclo_arestas": [],
        "tem_caminho": None,
        "caminho_vertices": [],
        "caminho_arestas": [],
    }


def formatar_status(valor: Optional[bool | None]) -> str:
    if valor == None:
        return "-"
    if valor is True:
        return "Sim"
    if valor is False:
        return "Não"
    return "Indeterminado"


def analisar_hamiltoniano(
    g: nx.Graph,
    max_passos: int = 250_000,
) -> Dict:
    """
    Verifica a existência de Ciclo Hamiltoniano e Caminho Hamiltoniano em um grafo simples.
    Retorna um dicionário com:
      - 'tem_ciclo': bool | None (None se atingir max_passos)
      - 'ciclo_vertices': List[int]
      - 'ciclo_arestas': List[Tuple[int, int]]
      - 'tem_caminho': bool | None
      - 'caminho_vertices': List[int]
      - 'caminho_arestas': List[Tuple[int, int]]
    """
    resultado = resultado_vazio()
    n = g.number_of_nodes()

    if n == 0:
        return resultado

    if n == 1:
        v0 = next(iter(g.nodes()))
        resultado["tem_caminho"] = True
        resultado["caminho_vertices"] = [v0]
        return resultado

    # Conexidade é obrigatória para ambos
    if not nx.is_connected(g):
        return resultado

    graus = dict(g.degree())
    folhas = [v for v, d in graus.items() if d == 1]

    # Mais de 2 folhas inviabiliza até caminho hamiltoniano
    if len(folhas) > 2:
        return resultado

    # Pré-ordena vizinhos pelo grau crescente (heurística de menor grau)
    adj = {
        u: sorted(g.neighbors(u), key=lambda w: graus[w])
        for u in g.nodes()
    }

    # --- A. BUSCA DE CICLO HAMILTONIANO ---
    pode_ter_ciclo = (
        n >= 3
        and len(folhas) == 0
        and next(nx.articulation_points(g), None) is None
    )

    if pode_ter_ciclo:
        inicio = min(g.nodes(), key=lambda v: graus[v])
        visitados = {inicio}
        trilha = [inicio]
        passos = [0]
        abortado = [False]

        def bt_ciclo(atual: int) -> bool:
            passos[0] += 1
            if passos[0] > max_passos:
                abortado[0] = True
                return False

            if len(trilha) == n:
                return g.has_edge(atual, inicio)

            candidatos = [w for w in adj[atual] if w not in visitados]
            candidatos.sort(
                key=lambda w: sum(1 for z in adj[w] if z not in visitados)
            )

            for nxt in candidatos:
                if len(trilha) == n - 1 and not g.has_edge(nxt, inicio):
                    continue
                visitados.add(nxt)
                trilha.append(nxt)
                if bt_ciclo(nxt):
                    return True
                trilha.pop()
                visitados.remove(nxt)
            return False

        if bt_ciclo(inicio):
            ciclo_v = trilha + [inicio]
            ciclo_e = [
                (ciclo_v[i], ciclo_v[i + 1]) for i in range(len(ciclo_v) - 1)
            ]
            resultado["tem_ciclo"] = True
            resultado["ciclo_vertices"] = ciclo_v
            resultado["ciclo_arestas"] = ciclo_e
            # Todo ciclo hamiltoniano também contém um caminho hamiltoniano
            resultado["tem_caminho"] = True
            resultado["caminho_vertices"] = trilha
            resultado["caminho_arestas"] = ciclo_e[:-1]
            return resultado
        if abortado[0]:
            resultado["tem_ciclo"] = None

    # --- B. BUSCA DE CAMINHO HAMILTONIANO (quando não há ciclo) ---
    candidatos_inicio = (
        folhas[:1] if folhas else sorted(g.nodes(), key=lambda v: graus[v])
    )

    for inicio in candidatos_inicio:
        visitados = {inicio}
        trilha = [inicio]
        passos = [0]
        abortado = [False]

        def bt_caminho(atual: int) -> bool:
            passos[0] += 1
            if passos[0] > max_passos:
                abortado[0] = True
                return False

            if len(trilha) == n:
                return True

            candidatos = [w for w in adj[atual] if w not in visitados]
            candidatos.sort(
                key=lambda w: sum(1 for z in adj[w] if z not in visitados)
            )

            for nxt in candidatos:
                visitados.add(nxt)
                trilha.append(nxt)
                if bt_caminho(nxt):
                    return True
                trilha.pop()
                visitados.remove(nxt)
            return False

        if bt_caminho(inicio):
            caminho_e = [
                (trilha[i], trilha[i + 1]) for i in range(len(trilha) - 1)
            ]
            resultado["tem_caminho"] = True
            resultado["caminho_vertices"] = trilha
            resultado["caminho_arestas"] = caminho_e
            return resultado
        if abortado[0]:
            resultado["tem_caminho"] = None
            break

    return resultado
