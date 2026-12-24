# -*- coding: utf-8 -*-
"""Wrapper fino sobre o MPV (`python-mpv`, requer `libmpv` instalado no
sistema - ver README.md) - único mecanismo de áudio do SIREN na v1. Sem
vídeo, sem interface própria do MPV; quem decide o que tocar é sempre quem
chama (`ui/main_window.py`), nunca este módulo."""
import mpv

# As seis faixas do equalizador do Spotify, em Hz.
BANDAS_EQUALIZADOR = (60, 150, 400, 1000, 2400, 15000)


def filtro_equalizador(ganhos):
    """Filtro do FFmpeg para os ganhos em dB de `BANDAS_EQUALIZADOR`; vazio
    com tudo em zero. O volume desce o tanto do maior ganho, para o reforço
    não distorcer."""
    if not any(ganhos):
        return ""
    partes = [f"volume={-max(0, *ganhos):g}dB"]
    partes += [f"equalizer=f={hz}:t=o:w=1:g={ganho:g}" for hz, ganho in zip(BANDAS_EQUALIZADOR, ganhos) if ganho]
    return f"lavfi=[{','.join(partes)}]"


class Player:
    def __init__(self):
        self._saida = "auto"
        self._filtro = ""
        self._mpv = mpv.MPV(video=False, ytdl=False)
        self._callback_fim_de_faixa = None
        self._callback_erro = None

        @self._mpv.event_callback("end-file")
        def _ao_terminar_arquivo(event):
            """`event.data` só existe pro tipo certo de evento (ver
            `mpv.MpvEvent.data`) - só chama o callback quando a faixa
            terminou SOZINHA (EOF de verdade), nunca em `parar()`/trocar de
            faixa manual (`ABORTED`) nem erro (`ERROR`). Achado real
            (2026-09-06, usuário: "quando clico em caos, só toca 1
            música") - faltava isso, o Caos nunca continuava sozinho."""
            dados = event.data
            if dados is None:
                return
            if dados.reason == mpv.MpvEventEndFile.EOF and self._callback_fim_de_faixa:
                self._callback_fim_de_faixa()
            elif dados.reason == mpv.MpvEventEndFile.ERROR and self._callback_erro:
                self._callback_erro()

    def observar_erro(self, callback):
        """`callback()` chamado quando o MPV desiste da faixa por erro (não
        abriu, ou o stream caiu no meio - por exemplo o endereço do YouTube
        venceu durante uma pausa longa). Antes esse fim era ignorado e a
        música parava em silêncio, com a interface ainda mostrando
        "tocando"."""
        self._callback_erro = callback

    def observar_fim_de_faixa(self, callback):
        """`callback()` chamado quando a faixa atual termina de tocar
        SOZINHA (chegou ao fim de verdade) - usado pra encadear a próxima
        sugestão do ECHO automaticamente, sem exigir clique manual em
        "Próximo" a cada faixa."""
        self._callback_fim_de_faixa = callback

    def tocar(self, resolved_stream, pausado=False, inicio=None):
        """Recebe um `ResolvedStream` já resolvido (ver `playback/resolver.py`)
        - este módulo nunca resolve URL sozinho, só reproduz.

        `pausado`/`inicio` (2026-09-26): retomar a última faixa ao reabrir o
        SIREN, carregada e pausada na posição salva. A pausa é sempre
        definida explicitamente: o MPV mantém `pause` entre arquivos, e sem
        isso a próxima faixa depois de uma retomada pausada também começaria
        pausada."""
        self._mpv.pause = bool(pausado)
        if inicio:
            self._mpv.loadfile(resolved_stream.url, start=f"{float(inicio):.1f}")
        else:
            self._mpv.play(resolved_stream.url)

    def definir_repetir_faixa(self, ligado):
        """Botão Repetir no modo "esta música" (2026-09-26): o próprio MPV
        recomeça o arquivo ao chegar no fim (`loop-file`), sem gerar o
        evento de fim de faixa - então o Caos/fila não avança sozinho. O
        "próximo" manual continua funcionando (carrega outro arquivo)."""
        self._mpv.loop_file = "inf" if ligado else "no"

    def alternar_pausa(self):
        self._mpv.pause = not self._mpv.pause

    def parar(self):
        self._mpv.stop()

    def definir_volume(self, volume_0_a_100):
        self._mpv.volume = max(0, min(100, volume_0_a_100))

    def buscar_posicao(self, segundos):
        """Move a faixa atual para uma posição absoluta em segundos."""
        self._mpv.time_pos = max(0.0, float(segundos))

    def recarregar_audio(self):
        """Recria a saída de áudio sem trocar de faixa (`ao-reload`). Se o
        aparelho escolhido sumiu, a do Windows assume."""
        self.definir_saida(self._saida)
        self._mpv.command("ao-reload")

    def listar_saidas(self):
        """`[(nome do MPV, descrição)]`; a primeira é a padrão do Windows."""
        return [("auto", "Padrão do Windows")] + [
            (d["name"], d["description"]) for d in self._mpv.audio_device_list if d["name"].startswith("wasapi/")
        ]

    def definir_saida(self, nome):
        """Aparelho que não está ligado agora cai na saída padrão, sem
        esquecer a escolha."""
        self._saida = nome or "auto"
        presentes = {n for n, _descricao in self.listar_saidas()}
        self._mpv.audio_device = self._saida if self._saida in presentes else "auto"

    def definir_equalizador(self, ganhos):
        filtro = filtro_equalizador(ganhos)
        if filtro != self._filtro:
            self._filtro = filtro
            self._mpv.af = filtro

    def diagnostico(self):
        """Propriedades do MPV que explicam uma posição parada, pro log."""
        nomes = ("time_pos", "playback_time", "audio_pts", "core_idle", "idle_active", "paused_for_cache", "seeking", "eof_reached", "current_ao")
        dados = {}
        for nome in nomes:
            try:
                dados[nome] = getattr(self._mpv, nome)
            except Exception as e:
                dados[nome] = f"erro: {e}"
        return dados

    @property
    def ocioso(self):
        """O MPV não tem faixa nenhuma carregada (acabou, ou desistiu dela)."""
        try:
            return bool(self._mpv.idle_active)
        except Exception:
            return False

    def _ler(self, propriedade):
        """Propriedade do MPV, ou `None` depois do `encerrar`: um timer da
        interface que dispara no fechamento lia o MPV já encerrado e
        gravava um `ShutdownError` no log a cada saída."""
        try:
            return getattr(self._mpv, propriedade)
        except mpv.ShutdownError:
            return None

    @property
    def pausado(self):
        return bool(self._ler("pause"))

    @property
    def posicao_segundos(self):
        return self._ler("time_pos")

    @property
    def duracao_segundos(self):
        return self._ler("duration")

    def encerrar(self):
        self._mpv.terminate()
