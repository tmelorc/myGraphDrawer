from PyQt6.QtGui import QUndoCommand


class ComandoSnapshotGrafo(QUndoCommand):
    """Comando genérico baseado em snapshots do ModeloGrafo para Undo/Redo."""

    def __init__(
        self,
        modelo,
        cena,
        estado_antes: dict,
        estado_depois: dict,
        descricao: str,
    ) -> None:
        super().__init__(descricao)
        self._modelo = modelo
        self._cena = cena
        self._estado_antes = estado_antes
        self._estado_depois = estado_depois
        # O QUndoStack chama redo() automaticamente no push();
        # como a ação já foi aplicada antes do push(), pulamos a primeira chamada.
        self._ignorar_primeiro_redo = True

    def _mesma_topologia(self) -> bool:
        g1 = self._estado_antes["grafo"]
        g2 = self._estado_depois["grafo"]
        return set(g1.nodes) == set(g2.nodes) and set(g1.edges) == set(g2.edges)

    def _aplicar_estado(self, estado_alvo: dict) -> None:
        if (
            self._mesma_topologia()
            and self._modelo.posicoes != estado_alvo["posicoes"]
            and hasattr(self._cena, "animar_para_layout")
        ):
            # Anima a partir da posição atual até o alvo, sem registrar novo Undo
            self._cena.animar_para_layout(
                estado_alvo["posicoes"],
                registrar_undo=False,
            )
            return

        self._modelo.restaurar_estado(estado_alvo)
        self._cena.reconstruir_do_modelo()

    def undo(self) -> None:
        self._aplicar_estado(self._estado_antes)
        # self._cena.reconstruir_do_modelo()

    def redo(self) -> None:
        if self._ignorar_primeiro_redo:
            self._ignorar_primeiro_redo = False
            return
        self._aplicar_estado(self._estado_depois)
        # self._cena.reconstruir_do_modelo()
