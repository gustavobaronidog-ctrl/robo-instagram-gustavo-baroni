#!/usr/bin/env python3
# Maestro (plantão): fica ligado ~50 min e confere a cada 5 min o que JÁ DEVIA ter ido ao ar hoje e ainda não foi.
# Publica no máximo 1 de cada tipo por conferência. Cada post é gravado no GitHub na hora.
import json, subprocess, sys, time
import publicar as P

# Horários de Brasília (minutos desde 00:00). Todos antes das 18h.
# Reels de carrossel e vídeos dinâmicos entram aqui quando forem produzidos (fila própria cada um).
from horarios import slots_do_dia

TIPOS = {
    "educativo": {"fila": "fila.json", "estado": "estado.json"},
    "noticia": {"fila": "fila_noticias.json", "estado": "estado_noticias.json", "reserva": ("fila_reserva.json", "estado_reserva.json")},
    "estrategia": {"fila": "fila_estrategia.json", "estado": "estado_estrategia.json"},
    "reflexao": {"fila": "fila_reflexao.json", "estado": "estado_reflexao.json"},
}
INICIO, LIMITE, DURACAO, INTERVALO = 7 * 60, 22 * 60, 50 * 60, 5 * 60
ESPACO = 20 * 60  # nunca publicar dois posts com menos de 20 min de diferença (evita bloqueio do Instagram)


def ultimo_post():
    try:
        return float(open("ultimo_post.txt").read().strip())
    except Exception:
        return 0.0


def sh(cmd):
    return subprocess.run(cmd, shell=True).returncode


def gravar():
    sh("git add estado*.json ultimo_post.txt; git add token.enc 2>/dev/null || true")
    if sh("git diff --staged --quiet") != 0:
        sh('git commit -q -m "maestro: avança as filas"')
        for _ in range(3):
            if sh("git pull --rebase -q && git push -q") == 0:
                break
            time.sleep(3)


def conferir(minutos):
    hoje = P.agora_brt().strftime("%Y-%m-%d")
    atrasado = 0
    for nome, t in TIPOS.items():
        try:
            ja = json.load(open(t["estado"])).get("por_dia", {}).get(hoje, 0)
        except FileNotFoundError:
            continue
        devidos = sorted(s for s in slots_do_dia(nome, hoje) if s <= minutos)
        if len(devidos) - ja <= 0:
            continue
        if time.time() - ultimo_post() < ESPACO:
            print(f"Espaçamento: último post há menos de 20 min; {nome} espera a próxima conferência.", flush=True)
            break
        print(f"{hoje} {minutos//60:02d}:{minutos%60:02d} DEVIDO e não publicado: {nome} (faltam {len(devidos)-ja}). Publicando 1.", flush=True)
        try:
            P.publicar(t["fila"], t["estado"], t.get("reserva"))
        except Exception as e:
            print(f"ERRO ao publicar {nome}: {e}", flush=True)
            if minutos - devidos[-1] > 90:
                atrasado = 1
            continue  # falhou: tenta o próximo tipo, sem travar a fila
        open("ultimo_post.txt", "w").write(str(time.time()))
        gravar()
        break  # no máximo 1 post por conferência; o resto sai nas próximas (20 em 20 min)
    return atrasado


def main():
    inicio, erro = time.time(), 0
    while True:
        agora = P.agora_brt()
        minutos = agora.hour * 60 + agora.minute
        if minutos < INICIO or minutos > LIMITE:
            print("Fora do horário (7h-22h): aguardando (a corrente nunca para, assim a manhã não depende do cron do GitHub).", flush=True)
            if time.time() - inicio + INTERVALO > DURACAO:
                break
            time.sleep(INTERVALO)
            continue
        sh("git pull --rebase -q")
        try:
            import importlib; importlib.reload(P)  # pega correções novas sem esperar a próxima rodada
        except Exception as e:
            print(f"reload falhou: {e}", flush=True)
        try:
            erro = conferir(minutos)
        except Exception as e:
            print(f"ERRO na conferência: {e}", flush=True)
        if time.time() - inicio + INTERVALO > DURACAO:
            break
        time.sleep(INTERVALO)
    return erro


if __name__ == "__main__":
    sys.exit(main())
