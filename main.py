#! /usr/bin/env python3
import sys
import argparse
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from janela_principal import JanelaPrincipal
from sobre import info_app, carregar_icone


def parse_args():
    parser = argparse.ArgumentParser(
        description="myGraphDrawer — Editor e analisador visual de grafos."
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        type=Path,
        help="Caminho opcional para um arquivo de grafo (.json) a ser aberto ao iniciar.",
    )
    # parse_known_args evita conflito caso o Qt receba flags próprias (ex.: -style, -platform)
    args, qt_args = parser.parse_known_args()
    return args, [sys.argv[0], *qt_args]


def _configurar_windows() -> None:
    """No Windows, um ID próprio faz a barra de tarefas usar o ícone do app
    em vez do ícone do python.exe."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            info_app.ID_APLICATIVO)
    except (AttributeError, OSError):
        pass


def main() -> None:
    args, qt_argv = parse_args()
    _configurar_windows()
    app = QApplication(sys.argv)
    app.setApplicationName(info_app.NOME)
    app.setApplicationVersion(info_app.VERSAO)
    # depois do QApplication: QPixmap exige
    app.setWindowIcon(carregar_icone())

    # app.setStyle("Fusion")

    janela = JanelaPrincipal()
    janela.show()

    if args.arquivo is not None:
        caminho = args.arquivo.expanduser().resolve()
        if caminho.is_file():
            janela.modelo.carregar_json(caminho)
            janela.cena.reconstruir_do_modelo()
            janela._arquivo_atual = caminho
            janela._atualizar_titulo()

            # todo: notificar que foi carregado ao abrir
            # janela.notificar_sequencia(
            #     Mensagem.ABRIR_GRAFO,
            #     janela.cena._mensagem_do_modo(),
            #     params_temp={"caminho": caminho},
            # )

        else:
            janela.statusBar().showMessage(
                f"Arquivo não encontrado: {args.arquivo}", 6000
            )

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
