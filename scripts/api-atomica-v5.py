"""
api-atomica-v5.py
=================
Consulta complementar das datas de Early Access (EA) via IStoreBrowseService/GetItems.

Por que este script existe:
  O appdetails (coleta V2) só informa a data de lançamento ATUAL do jogo. Quando um jogo
  sai do Early Access, a Steam troca essa data pela da versão 1.0 e retira o gênero
  "Early Access". Exemplo: Caves of Qud (appid 333640) aparece na base como lançado em
  2024, mas está à venda desde 2015.

O que ele faz:
  Para os appids que já estão em data/steam-jogos-v2.csv, pede ao GetItems (mesma Web API
  da Steam usada pelo GetAppList do coletor V2, 200 jogos por chamada, sem chave) o bloco
  'release', que traz:
    steam_release_date              data de lançamento atual
    original_steam_release_date     data de entrada na loja, quando diferente da atual
    release_from_early_access_date  data de saída do EA (nem sempre preenchida)
    is_early_access                 True se ainda está em EA na data da consulta
  Nada além disso é consultado.

Saídas:
  checkpoints_v5/release_dict-v5.p      {appid: bloco 'release', {} se vazio, None se a loja não devolveu}
  data/steam-early-access-v5.csv        uma linha por jogo, com as datas e a data da consulta

Como pausar com segurança:
  Pressione CTRL + C UMA VEZ e aguarde a mensagem de confirmação.

Como retomar:
  Execute o script novamente. Ele carrega o checkpoint e segue de onde parou.
"""

import os
import sys
import json
import time
import pickle
import requests
import pandas as pd
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


# ══════════════════════════════════════════════════════════════
# CONFIGURAÇÕES
# ══════════════════════════════════════════════════════════════

BASE_DIR    = Path(__file__).resolve().parent.parent
CSV_JOGOS   = BASE_DIR / "data" / "steam-jogos-v2.csv"
CSV_SAIDA   = BASE_DIR / "data" / "steam-early-access-v5.csv"
CKPT_V5_DIR = BASE_DIR / "checkpoints_v5"
CKPT_PATH   = CKPT_V5_DIR / "release_dict-v5.p"

URL = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/"

TAMANHO_LOTE           = 200     # com 250 appids de 7 dígitos a URL passa de 8 KB e a Steam devolve 414
DELAY_BETWEEN_REQUESTS = 1.5     # mesmo intervalo usado no appdetails/appreviews
DELAY_RATE_LIMIT       = 60      # segundos de pausa ao receber 429
CHECKPOINT_INTERVAL    = 20      # salvar a cada N lotes


# ══════════════════════════════════════════════════════════════
# FUNÇÕES
# ══════════════════════════════════════════════════════════════

def print_log(*args):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ", end="")
    print(*args, flush=True)


def save_pickle_atomic(final_path: Path, obj):
    tmp_path = final_path.with_suffix(final_path.suffix + ".tmp")
    with open(tmp_path, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp_path, final_path)


def fetch_lote(appids):
    """
    Retorna:
        dict {appid: bloco release ({} se o jogo não tem bloco)}
        None          falha na consulta
        'RATE_LIMIT'  recebeu HTTP 429
    """
    entrada = {
        "ids": [{"appid": int(a)} for a in appids],
        "context": {"language": "english", "country_code": "BR"},
        "data_request": {"include_release": True},
    }
    try:
        resp = requests.get(URL, params={"input_json": json.dumps(entrada)}, timeout=30)
    except Exception:
        return None

    if resp.status_code == 429:
        return "RATE_LIMIT"
    if resp.status_code != 200:
        return None

    try:
        itens = resp.json()["response"].get("store_items", [])
    except Exception:
        return None

    saida = {}
    for item in itens:
        if item.get("success") == 1 and "appid" in item:
            saida[int(item["appid"])] = item.get("release") or {}
    return saida


def para_data(ts):
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).date().isoformat()


def exportar_csv(release_dict, data_consulta):
    linhas = []
    for appid, r in release_dict.items():
        bloco = r or {}
        linhas.append({
            "appid": appid,
            "devolvido_pela_loja": r is not None,
            "steam_release_date": para_data(bloco.get("steam_release_date")),
            "original_steam_release_date": para_data(bloco.get("original_steam_release_date")),
            "release_from_early_access_date": para_data(bloco.get("release_from_early_access_date")),
            "is_early_access": bool(bloco.get("is_early_access", False)),
            "data_consulta": data_consulta,
        })
    pd.DataFrame(linhas).sort_values("appid").to_csv(CSV_SAIDA, index=False, encoding="utf-8-sig")
    print_log(f"CSV salvo em {CSV_SAIDA} ({len(linhas):,} jogos)")


# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════

def main():
    CKPT_V5_DIR.mkdir(exist_ok=True)
    data_consulta = datetime.now().date().isoformat()

    appids = pd.read_csv(CSV_JOGOS, usecols=["appid"], encoding="utf-8-sig")["appid"].astype(int).tolist()
    release_dict = pickle.load(open(CKPT_PATH, "rb")) if CKPT_PATH.exists() else {}
    pendentes = [a for a in appids if a not in release_dict]
    print_log(f"jogos na base: {len(appids):,} | já consultados: {len(release_dict):,} | pendentes: {len(pendentes):,}")

    lotes = [pendentes[i:i + TAMANHO_LOTE] for i in range(0, len(pendentes), TAMANHO_LOTE)]
    try:
        for n, lote in enumerate(lotes, 1):
            while True:
                res = fetch_lote(lote)
                if res == "RATE_LIMIT":
                    print_log(f"HTTP 429, pausando {DELAY_RATE_LIMIT}s")
                    time.sleep(DELAY_RATE_LIMIT)
                    continue
                break

            if res is None:
                print_log(f"lote {n} falhou, fica para a próxima execução")
            else:
                for a in lote:
                    release_dict[a] = res.get(a)

            if n % CHECKPOINT_INTERVAL == 0:
                save_pickle_atomic(CKPT_PATH, release_dict)
                print_log(f"lote {n}/{len(lotes)} | checkpoint salvo ({len(release_dict):,} jogos)")
            time.sleep(DELAY_BETWEEN_REQUESTS)

    except KeyboardInterrupt:
        print_log("interrompido, salvando checkpoint...")
        save_pickle_atomic(CKPT_PATH, release_dict)
        print_log("checkpoint salvo, pode fechar o terminal.")
        return

    save_pickle_atomic(CKPT_PATH, release_dict)
    faltam = [a for a in appids if a not in release_dict]
    print_log(f"fim: {len(release_dict):,} jogos consultados | ainda pendentes: {len(faltam):,}")
    exportar_csv(release_dict, data_consulta)


if __name__ == "__main__":
    main()
